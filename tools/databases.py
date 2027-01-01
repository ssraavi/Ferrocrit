"""Runs the database checks against real servers in Docker.

`start` creates a certificate authority and starts the servers, `check`
waits for them and runs the program, and `stop` removes them:

    python3 tools/databases.py start
    python3 tools/databases.py check build/databases
    python3 tools/databases.py stop
"""

import argparse
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

CERTIFICATES = Path("build/certificates").resolve()
AUTHORITY = CERTIFICATES / "ca.pem"
# The servers live as long as one run and listen on this machine only.
PASSWORD = "scratch"
SQL_TLS = (
    "--ssl-ca=/tls/ca.pem",
    "--ssl-cert=/tls/server.pem",
    "--ssl-key=/tls/server.key",
)
START_SECONDS = 120
CHECK_SECONDS = 120


@dataclass(frozen=True)
class Server:
    """A database server and the ways to connect to it.

    Attributes:
        name: The name of the container.
        image: The image to run.
        port: The port inside the container.
        host_port: The port on this machine.
        env: The environment of the container.
        args: The arguments of the server.
        ready: A command in the container that succeeds once it is ready.
        urls: The URLs to check, in order.
    """

    name: str
    image: str
    port: int
    host_port: int
    env: tuple[str, ...]
    args: tuple[str, ...]
    ready: tuple[str, ...]
    urls: tuple[str, ...]


def sql_server(name, image, client, prefix, host_port, plain):
    """Describes a server that speaks the MySQL protocol.

    Args:
        name: The name of the container.
        image: The image to run.
        client: The command line client in the image.
        prefix: What the image's environment variables start with.
        host_port: The port on this machine.
        plain: The query string for a connection without TLS.

    Returns:
        The server.
    """
    url = f"mysql://root:{PASSWORD}@localhost:{host_port}/scratch"
    return Server(
        name=name,
        image=image,
        port=3306,
        host_port=host_port,
        env=(
            f"{prefix}_ROOT_PASSWORD={PASSWORD}",
            f"{prefix}_DATABASE=scratch",
        ),
        args=SQL_TLS,
        ready=(
            client,
            "--host=127.0.0.1",
            "--user=root",
            f"--password={PASSWORD}",
            "--execute=SELECT 1",
            "scratch",
        ),
        # A login over TLS lets the server remember the password, which
        # would hide the key exchange of the login without it.
        urls=(f"{url}{plain}", f"{url}?tls={AUTHORITY}"),
    )


MONGO_URL = "mongodb://localhost:13319/scratch"
SERVERS = (
    sql_server(
        "ferrocrit-mysql", "mysql:8.0", "mysql", "MYSQL", 13316, "?keys=yes"
    ),
    sql_server(
        "ferrocrit-mariadb",
        "mariadb:10.11",
        "mariadb",
        "MARIADB",
        13317,
        "",
    ),
    Server(
        name="ferrocrit-postgres",
        image="postgres:16",
        port=5432,
        host_port=13318,
        env=(f"POSTGRES_PASSWORD={PASSWORD}", "POSTGRES_DB=scratch"),
        args=(),
        ready=("pg_isready", "--host=127.0.0.1"),
        urls=(
            (
                f"postgres://postgres:{PASSWORD}@127.0.0.1:13318/scratch"
                "?sslmode=disable"
            ),
        ),
    ),
    Server(
        name="ferrocrit-mongo",
        image="mongo:8.0",
        port=27017,
        host_port=13319,
        env=(),
        args=(
            "--tlsMode=preferTLS",
            "--tlsCertificateKeyFile=/tls/both.pem",
            "--tlsCAFile=/tls/ca.pem",
            "--tlsAllowConnectionsWithoutCertificates",
        ),
        ready=("mongosh", "--quiet", "--eval", "db.version()"),
        urls=(MONGO_URL, f"{MONGO_URL}?tls={AUTHORITY}"),
    ),
)


def capture(*command):
    """Runs a command and waits for it.

    Args:
        *command: The program and its arguments.

    Returns:
        The exit code, and everything it printed.
    """
    done = subprocess.run(
        command,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=CHECK_SECONDS,
    )
    return done.returncode, done.stdout


def openssl(*args):
    """Runs openssl in the certificate directory.

    Args:
        *args: The arguments.
    """
    subprocess.run(
        ("openssl", *args),
        cwd=CERTIFICATES,
        check=True,
        capture_output=True,
    )


def create_certificates():
    """Creates an authority and a certificate for `localhost`."""
    CERTIFICATES.mkdir(parents=True, exist_ok=True)
    new_key = (
        "-newkey",
        "ec",
        "-pkeyopt",
        "ec_paramgen_curve:prime256v1",
        "-nodes",
        "-days",
        "30",
    )
    openssl(
        "req", "-x509", *new_key,
        "-subj", "/CN=Ferrocrit checks",
        "-keyout", "ca.key", "-out", "ca.pem",
    )  # fmt: skip
    openssl(
        "req", "-x509", *new_key,
        "-subj", "/CN=localhost",
        "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1",
        "-addext", "basicConstraints=critical,CA:FALSE",
        "-CA", "ca.pem", "-CAkey", "ca.key",
        "-keyout", "server.key", "-out", "server.pem",
    )  # fmt: skip
    key = CERTIFICATES / "server.key"
    both = CERTIFICATES / "both.pem"
    both.write_text(
        (CERTIFICATES / "server.pem").read_text() + key.read_text()
    )
    # The servers run as other users.
    for path in (key, both):
        path.chmod(0o644)


def start(server):
    """Starts a server, and downloads its image when it is missing.

    Args:
        server: The server to start.
    """
    env = [part for value in server.env for part in ("--env", value)]
    subprocess.run(
        (
            "docker", "run", "--detach", "--quiet",
            "--name", server.name,
            "--publish", f"127.0.0.1:{server.host_port}:{server.port}",
            "--volume", f"{CERTIFICATES}:/tls:ro",
            *env, server.image, *server.args,
        ),
        check=True,
    )  # fmt: skip


def wait_for(server):
    """Waits until a server answers.

    Args:
        server: The server to wait for.

    Returns:
        Whether it answered in time.
    """
    deadline = time.monotonic() + START_SECONDS
    while time.monotonic() < deadline:
        code, _ = capture("docker", "exec", server.name, *server.ready)
        if code == 0:
            return True
        time.sleep(0.5)
    return False


def check(server, program):
    """Runs the program with every URL of a server.

    Args:
        server: The server to check.
        program: The path of the program.

    Returns:
        Whether everything passed, and what the program printed.
    """
    if not wait_for(server):
        _, logs = capture("docker", "logs", "--tail", "50", server.name)
        return False, f"== {server.name} did not start\n{logs}"
    passed = True
    output = []
    for url in server.urls:
        code, text = capture(program, url)
        passed = passed and code == 0
        output.append(f"== {url}\n{text}")
    return passed, "".join(output)


def main():
    """Runs the command line.

    Returns:
        The exit code.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("start")
    commands.add_parser("stop")
    commands.add_parser("check").add_argument("program")
    options = parser.parse_args()
    if options.command == "stop":
        names = [server.name for server in SERVERS]
        code, text = capture("docker", "rm", "--force", "--volumes", *names)
        print(text, end="")
        return code
    with ThreadPoolExecutor(len(SERVERS)) as pool:
        if options.command == "start":
            create_certificates()
            list(pool.map(start, SERVERS))
            return 0
        program = str(Path(options.program).resolve())
        results = list(pool.map(lambda one: check(one, program), SERVERS))
    for _, output in results:
        print(output, end="")
    return 0 if all(passed for passed, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
