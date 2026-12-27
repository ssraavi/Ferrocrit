"""Compare HTTP throughput of Siderite and Ferrocrit with wrk.

The server is pinned to one core and wrk to another, so they never compete.
Trials are paired and alternate which server runs first. Only the measured
server is running during a trial. A trial with an error or a non-2xx
response stops the run instead of entering the results.
"""

import argparse
import json
import os
import re
import shutil
import signal
import sqlite3
import statistics
import subprocess
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

PORT = 9300
BASE = f"http://127.0.0.1:{PORT}"
SERVER_CORE, CLIENT_CORE = 0, 1
SEED_ROWS = 100
SCHEMA = (
    "CREATE TABLE todos (id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "title TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0)"
)


@dataclass(frozen=True)
class Workload:
    """One request repeated by the load generator.

    Attributes:
        name: Label used in reports.
        app: Which application serves it: hello or todo.
        path: Request path.
        body: JSON body to POST, or None for GET.
        full_sync: Whether SQLite flushes every commit.
    """

    name: str
    app: str
    path: str
    body: str | None = None
    full_sync: bool = False


WORKLOADS = [
    Workload("GET / (text)", "hello", "/"),
    Workload("GET /hello/world (path)", "hello", "/hello/world"),
    Workload("POST /echo (JSON)", "hello", "/echo", '{"message":"hello"}'),
    Workload("GET /todos (20 rows)", "todo", "/todos"),
    Workload("GET /todos/1 (by key)", "todo", "/todos/1"),
    Workload("POST /todos (WAL, NORMAL)", "todo", "/todos", '{"title":"b"}'),
    Workload(
        "POST /todos (WAL, FULL)", "todo", "/todos", '{"title":"b"}', True
    ),
]


def command(
    framework: str, bins: Path, load: Workload, db: str
) -> tuple[list[str], dict[str, str]]:
    """Build the command that starts a server.

    Args:
        framework: siderite or ferrocrit.
        bins: Directory holding that framework's two binaries.
        load: The workload to serve.
        db: Path of the SQLite file.

    Returns:
        The argument list and extra environment variables.
    """
    addr = ["--addr", f"127.0.0.1:{PORT}"]
    if framework == "siderite":
        profile = "wal-full" if load.full_sync else "wal-normal"
        env = {"DATABASE_URL": f"sqlite://{db}", "SQLITE_PROFILE": profile}
        if load.app == "hello":
            return [str(bins / "hello_world"), "run", *addr], env
        return [str(bins / "siderite_todo"), *addr], env
    env = {"SQLITE_SYNC": "FULL" if load.full_sync else "NORMAL"}
    if load.app == "hello":
        return [str(bins / "hello"), str(PORT)], env
    return [str(bins / "todo"), str(PORT), db], env


def seed(path: str) -> None:
    """Create the todo table with its initial rows.

    Args:
        path: SQLite file to create.
    """
    rows = [(f"todo {i}",) for i in range(SEED_ROWS)]
    with sqlite3.connect(path) as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute(SCHEMA)
        conn.executemany("INSERT INTO todos (title) VALUES (?)", rows)
    conn.close()


def count_rows(path: str) -> int:
    """Count the stored todos after a server stopped.

    Args:
        path: SQLite file to read.

    Returns:
        Number of rows.
    """
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT COUNT(*) FROM todos").fetchone()[0]
    finally:
        conn.close()


def wait_ready(path: str) -> None:
    """Wait until the server answers.

    Args:
        path: A path that answers GET.

    Raises:
        RuntimeError: The server did not start in ten seconds.
    """
    for _ in range(200):
        try:
            urllib.request.urlopen(BASE + path, timeout=1).read()
            return
        except OSError:
            time.sleep(0.05)
    raise RuntimeError("server did not start")


def peak_rss_mb(pid: int) -> float:
    """Read a process's peak resident memory.

    Args:
        pid: Process id.

    Returns:
        Mebibytes.
    """
    status = Path(f"/proc/{pid}/status").read_text()
    return int(re.search(r"VmHWM:\s+(\d+)", status)[1]) / 1024


def cpu_seconds(pid: int) -> float:
    """Read the CPU time a process has used, in user and kernel mode.

    Args:
        pid: Process id.

    Returns:
        Seconds.
    """
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    ticks = int(fields[11]) + int(fields[12])
    return ticks / os.sysconf("SC_CLK_TCK")


def run_wrk(load: Workload, seconds: int, connections: int) -> dict:
    """Run the load generator once.

    Args:
        load: The workload.
        seconds: Measured duration.
        connections: Open keep-alive connections.

    Returns:
        Requests per second, p50 and p99 latency in ms, and the total.

    Raises:
        RuntimeError: A request failed or was not answered with 2xx.
    """
    pin = ["taskset", "-c", str(CLIENT_CORE)]
    args = [*pin, "wrk", "-t1", f"-c{connections}", f"-d{seconds}s"]
    args.append("--latency")
    with tempfile.NamedTemporaryFile("w", suffix=".lua") as script:
        if load.body is not None:
            script.write(
                'wrk.method = "POST"\n'
                f"wrk.body = {json.dumps(load.body)}\n"
                'wrk.headers["Content-Type"] = "application/json"\n'
            )
            script.flush()
            args += ["-s", script.name]
        out = subprocess.run(
            [*args, BASE + load.path],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    if "Non-2xx" in out or "Socket errors" in out:
        raise RuntimeError(f"{load.name} had failures:\n{out}")
    scale = {"us": 0.001, "ms": 1.0, "s": 1000.0}

    def latency(percent: int) -> float:
        found = re.search(rf"{percent}%\s+([\d.]+)(us|ms|s)", out)
        return float(found[1]) * scale[found[2]]

    return {
        "rps": float(re.search(r"Requests/sec:\s+([\d.]+)", out)[1]),
        "p50_ms": latency(50),
        "p99_ms": latency(99),
        "requests": int(re.search(r"(\d+) requests in", out)[1]),
    }


def trial(
    framework: str, bins: Path, load: Workload, seconds: int, conns: int
) -> dict:
    """Start one server, warm it, measure it and stop it.

    Args:
        framework: siderite or ferrocrit.
        bins: Directory with its binaries.
        load: The workload.
        seconds: Measured duration.
        conns: Open connections.

    Returns:
        The metrics of run_wrk, plus peak memory, server CPU time per
        request and the share of its core the server used.

    Raises:
        RuntimeError: A request failed, or committed rows are missing.
    """
    folder = tempfile.mkdtemp(prefix="ferrocrit-bench-")
    db = os.path.join(folder, "todo.db")
    seed(db)
    args, extra = command(framework, bins, load, db)
    server = subprocess.Popen(
        ["taskset", "-c", str(SERVER_CORE), *args],
        env={**os.environ, "BLOOD_THREADS": "1", **extra},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        cwd=folder,
    )
    try:
        wait_ready("/health" if load.app == "todo" else "/")
        warm = run_wrk(load, 2, conns)
        before = cpu_seconds(server.pid)
        result = run_wrk(load, seconds, conns)
        used = cpu_seconds(server.pid) - before
        result["cpu_us"] = used * 1e6 / result["requests"]
        result["core_share"] = used / seconds
        result["peak_rss_mb"] = peak_rss_mb(server.pid)
    finally:
        server.send_signal(signal.SIGTERM)
        server.wait(20)
    if load.app == "todo" and load.body is not None:
        stored = count_rows(db) - SEED_ROWS
        answered = warm["requests"] + result["requests"]
        if stored < answered:
            raise RuntimeError(f"{stored} rows for {answered} answers")
    shutil.rmtree(folder)
    return result


def summarize(trials: list[dict]) -> dict:
    """Reduce repeated trials to medians.

    Args:
        trials: Results of the same server and workload.

    Returns:
        The median of each metric, and the range of throughput.
    """
    keys = (
        "rps",
        "p50_ms",
        "p99_ms",
        "peak_rss_mb",
        "cpu_us",
        "core_share",
    )
    summary = {k: statistics.median(t[k] for t in trials) for k in keys}
    rates = [t["rps"] for t in trials]
    return {**summary, "rps_min": min(rates), "rps_max": max(rates)}


def main() -> None:
    """Run the chosen workloads, saving JSON results after each one.

    Results already in the output file are kept unless they are rerun.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--siderite", type=Path, required=True)
    parser.add_argument("--ferrocrit", type=Path, required=True)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--seconds", type=int, default=8)
    parser.add_argument("--connections", type=int, default=32)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--only", default="", help="run workloads whose name contains this"
    )
    args = parser.parse_args()
    bins = {
        "siderite": args.siderite.resolve(),
        "ferrocrit": args.ferrocrit.resolve(),
    }
    report = {}
    if args.output.exists():
        report = json.loads(args.output.read_text())
    for load in WORKLOADS:
        if args.only not in load.name:
            continue
        trials = {name: [] for name in bins}
        for run in range(args.runs):
            order = list(bins) if run % 2 == 0 else list(bins)[::-1]
            for name in order:
                trials[name].append(
                    trial(
                        name, bins[name], load, args.seconds, args.connections
                    )
                )
        report[load.name] = {
            name: {**summarize(runs), "trials": runs}
            for name, runs in trials.items()
        }
        rates = {n: round(r["rps"]) for n, r in report[load.name].items()}
        args.output.write_text(json.dumps(report, indent=2) + "\n")
        print(load.name, rates, flush=True)


if __name__ == "__main__":
    main()
