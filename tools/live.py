"""Checks the server features of ``examples/chat`` over real sockets.

Usage: ``python3 tools/live.py PROGRAM``, where ``PROGRAM`` is the built
chat example. It needs ``curl`` with HTTP/2 and ``openssl``.
"""

import base64
import gzip
import http.client
import json
import os
import pathlib
import re
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "examples" / "chat" / "public"
HOST = "127.0.0.1"


class Server:
    """A running chat server that stops with the ``with`` block."""

    def __init__(self, program, *extra):
        """Starts the server and waits until it accepts connections.

        Args:
            program: Path of the built example.
            *extra: Arguments after the port and the public folder.
        """
        with socket.socket() as probe:
            probe.bind((HOST, 0))
            self.port = probe.getsockname()[1]
        self.process = subprocess.Popen(
            [program, str(self.port), str(PUBLIC), *extra],
            stderr=subprocess.PIPE,
            text=True,
        )
        self.log = ""
        for _ in range(100):
            try:
                socket.create_connection((HOST, self.port), 1).close()
                return
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("the server does not start")

    def __enter__(self):
        """Returns the server."""
        return self

    def __exit__(self, *_):
        """Stops the server and checks that it ended cleanly."""
        self.process.send_signal(signal.SIGTERM)
        _, self.log = self.process.communicate(timeout=15)
        check("the server stops cleanly", self.process.returncode == 0)

    def call(self, method, path, body=None, headers=None):
        """Sends a request.

        Returns:
            The status, the headers and the body.
        """
        client = http.client.HTTPConnection(HOST, self.port, timeout=10)
        client.request(method, path, body, headers or {})
        answer = client.getresponse()
        data = answer.read()
        client.close()
        return answer.status, answer.headers, data


class WebSocket:
    """A small WebSocket client."""

    def __init__(self, port, path, origin=None, window=None):
        """Connects and sends the handshake.

        Args:
            port: Port of the server.
            path: Path of the route.
            origin: Value of the ``Origin`` header, if any.
            window: Size of the receive buffer; the system's by default.
        """
        self.socket = socket.socket()
        self.socket.settimeout(10)
        if window:
            self.socket.setsockopt(
                socket.SOL_SOCKET, socket.SO_RCVBUF, window
            )
        self.socket.connect((HOST, port))
        key = base64.b64encode(os.urandom(16)).decode()
        lines = [
            f"GET {path} HTTP/1.1",
            f"Host: {HOST}:{port}",
            "Connection: keep-alive, Upgrade",
            "Upgrade: websocket",
            "Sec-WebSocket-Version: 13",
            f"Sec-WebSocket-Key: {key}",
        ]
        if origin:
            lines.append(f"Origin: {origin}")
        self.socket.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
        self.file = self.socket.makefile("rb")
        self.status = int(self.file.readline().split()[1])
        self.head = b""
        while (line := self.file.readline()) not in (b"\r\n", b""):
            self.head += line.lower()

    def send(self, opcode, payload, fin=True, masked=True):
        """Sends one frame."""
        self.socket.sendall(frame(opcode, payload, fin, masked))

    def receive(self):
        """Returns the opcode and payload of the next frame."""
        head = self.file.read(2)
        if len(head) < 2:
            return None, b""
        size = head[1] & 0x7F
        if size == 126:
            size = int.from_bytes(self.file.read(2), "big")
        elif size == 127:
            size = int.from_bytes(self.file.read(8), "big")
        return head[0] & 15, self.file.read(size)


def frame(opcode, payload, fin=True, masked=True):
    """Encodes one WebSocket frame."""
    size = len(payload)
    bit = 0x80 if masked else 0
    out = bytes([(0x80 if fin else 0) | opcode])
    if size < 126:
        out += bytes([bit | size])
    elif size < 65536:
        out += bytes([bit | 126]) + size.to_bytes(2, "big")
    else:
        out += bytes([bit | 127]) + size.to_bytes(8, "big")
    if not masked:
        return out + payload
    mask = os.urandom(4)
    data = bytes(byte ^ mask[i % 4] for i, byte in enumerate(payload))
    return out + mask + data


FAILURES = []


def check(name, holds, detail=""):
    """Prints and remembers the outcome of one check."""
    print("ok  " if holds else "FAIL", name, "" if holds else detail)
    if not holds:
        FAILURES.append(name)


def check_logout(server):
    """Checks that a logout also ends copies of the cookie."""
    form_type = {"Content-Type": "application/x-www-form-urlencoded"}
    _, headers, _ = server.call("POST", "/login", "name=eve", form_type)
    login = {
        "Content-Type": "application/json",
        "Cookie": (headers["Set-Cookie"] or "").split(";")[0],
    }
    status, headers, _ = server.call("POST", "/logout", headers=login)
    gone = "Max-Age=0" in (headers["Set-Cookie"] or "")
    check("a logout deletes the cookie", status == 200 and gone)
    text = json.dumps({"text": "hi"})
    status, _, _ = server.call("POST", "/rooms/a", text, login)
    check("a copied cookie ends with the logout", status == 401)


def check_large_upload(server, login):
    """Sends a file in parts and continues after a lost connection.

    Args:
        server: The running server.
        login: Headers with the cookie of a session.
    """
    data = os.urandom(20_000_000)
    size = 1_500_000
    headers = {"Cookie": login["Cookie"], "Tus-Resumable": "1.0.0"}
    start = headers | {"Upload-Length": str(len(data))}
    status, answer, _ = server.call("POST", "/uploads", headers=start)
    path = answer["Location"] or ""
    check("a large upload starts", status == 201 and path, status)
    part = headers | {"Content-Type": "application/offset+octet-stream"}
    # The connection breaks in the middle of the first part.
    with socket.create_connection((HOST, server.port)) as broken:
        lines = [f"PATCH {path} HTTP/1.1", f"Host: {HOST}"]
        lines += [f"{name}: {value}" for name, value in part.items()]
        lines += ["Upload-Offset: 0", f"Content-Length: {size}"]
        head = "\r\n".join(lines) + "\r\n\r\n"
        broken.sendall(head.encode() + data[: size // 2])
    _, answer, _ = server.call("HEAD", path, headers=headers)
    offset = int(answer["Upload-Offset"])
    check("a broken part leaves no bytes", offset == 0, offset)
    while offset < len(data):
        status, answer, body = server.call(
            "PATCH",
            path,
            data[offset : offset + size],
            part | {"Upload-Offset": str(offset)},
        )
        if status != 204:
            check("a part is accepted", False, body)
            return
        offset = int(answer["Upload-Offset"])
    stored = pathlib.Path("build") / path.lstrip("/")
    check("the parts make the file", stored.read_bytes() == data)
    status, _, _ = server.call("DELETE", path, headers=headers)
    check("an upload can be deleted", status == 204 and not stored.exists())


def check_requests(server):
    """Checks forms, sessions, files, middleware and pages."""
    status, headers, body = server.call(
        "POST",
        "/login",
        "name=ada",
        {"Content-Type": "application/x-www-form-urlencoded"},
    )
    cookie = (headers["Set-Cookie"] or "").split(";")[0]
    check("a form logs in", status == 200 and body == b"Hello, ada!", body)
    check("headers are secured", headers["X-Frame-Options"] == "DENY")
    check("requests get an id", len(headers["X-Request-Id"]) == 22)
    json_type = {"Content-Type": "application/json"}
    text = json.dumps({"text": "hi " * 100})
    status, headers, _ = server.call("POST", "/rooms/a", text, json_type)
    asks = headers["WWW-Authenticate"] == "Session"
    check("posting needs a login", status == 401 and asks)
    forged = {**json_type, "Cookie": cookie[:-2] + "xx"}
    status, _, _ = server.call("POST", "/rooms/a", text, forged)
    check("a forged session is refused", status == 401)
    login = {**json_type, "Cookie": cookie}
    for _ in range(25):
        status, _, body = server.call("POST", "/rooms/a", text, login)
    check("a message is stored", status == 201, body)
    check("names of the output are used", "body" in json.loads(body))
    status, headers, body = server.call(
        "GET",
        "/rooms/a?page=2&size=20",
        headers={"Accept-Encoding": "gzip"},
    )
    packed = headers["Content-Encoding"] == "gzip"
    page = json.loads(gzip.decompress(body) if packed else body)
    check("responses are compressed", packed, headers.items())
    check("lists have pages", len(page["items"]) == 5 and page["total"] == 25)
    check_logout(server)
    status, _, _ = server.call("GET", "/rooms/a?page=0")
    check("pages are validated", status == 422)
    upload = (
        b"--XX\r\nContent-Disposition: form-data; name=\"f\"; "
        b"filename=\"a.bin\"\r\n\r\n\x00\xff\r\n\r\n--XX--\r\n"
    )
    status, _, body = server.call(
        "POST",
        "/files",
        upload,
        {"Content-Type": "multipart/form-data; boundary=XX"},
    )
    expected = [{"filename": "a.bin", "size": 4}]
    check("files are uploaded", json.loads(body) == expected, body)
    status, headers, body = server.call("GET", "/static/index.html")
    check("files are served", status == 200 and b"<title>Chat" in body)
    again = {"If-None-Match": headers["ETag"] or ""}
    status, _, _ = server.call("GET", "/static/index.html", headers=again)
    check("unchanged files are not sent", status == 304, status)
    status, _, _ = server.call("GET", "/static/../main.blood")
    status2, _, _ = server.call("GET", "/static/%2e%2e/main.blood")
    check("the folder is not left", {status, status2} <= {400, 403, 404})
    status, _, body = server.call("GET", "/health/ready")
    check("the health is reported", status == 200 and b"database" in body)
    origin = {"Origin": "https://a.example"}
    _, headers, _ = server.call("GET", "/health/live", headers=origin)
    allowed = headers["Access-Control-Allow-Origin"]
    check("known origins are allowed", allowed == "https://a.example")
    _, _, body = server.call("GET", "/openapi.json")
    schemes = json.loads(body)["components"]["securitySchemes"]
    check("security is documented", schemes["session"]["in"] == "cookie")
    check_large_upload(server, login)
    client = {"X-Client": "greedy"}
    codes = [
        server.call("GET", "/health/live", headers=client)[0]
        for _ in range(400)
    ]
    check("calls are limited", 429 in codes and codes[0] == 200)
    return login


def check_sockets(server, login):
    """Checks WebSockets and event streams across both workers."""
    path = "/rooms/a/socket"
    peers = [WebSocket(server.port, path) for _ in range(12)]
    check("sockets open", all(peer.status == 101 for peer in peers))
    leaks = any(b"ferrocrit" in peer.head for peer in peers)
    check("internal headers stay inside", not leaks)
    welcome = [peer.receive() for peer in peers]
    check("sockets are greeted", set(welcome) == {(1, b"Welcome to a")})
    streams = []
    for _ in range(8):
        client = http.client.HTTPConnection(HOST, server.port, timeout=10)
        client.request("GET", "/rooms/a/events")
        streams.append(client.getresponse())
    kind = streams[0].headers["Content-Type"]
    check("streams open", kind.startswith("text/event-stream"), kind)
    ready = [read_event(stream) for stream in streams]
    check("streams start at once", ready == [{"event": "ready"}] * 8, ready)
    first = peers[0]
    first.send(1, b"hel", fin=False)
    first.send(9, b"?")
    first.send(0, "l\u00f6".encode())
    check("pings are answered", first.receive() == (10, b"?"))
    heard = {peer.receive() for peer in peers}
    check("messages reach every worker", heard == {(1, "hell\u00f6".encode())})
    events = [read_event(stream) for stream in streams]
    said = {"event": "said", "data": "hell\u00f6"}
    check("streams get messages", events == [said] * 8, events)
    server.call("POST", "/rooms/a", '{"text":"over http"}', login)
    heard = {peer.receive()[1] for peer in peers}
    check("handlers reach sockets", b"over http" in b"".join(heard))
    big = os.urandom(300_000)
    first.send(2, big)
    check("large messages work", first.receive() == (2, big))
    first.send(8, b"\x03\xe8")
    check("closing is confirmed", first.receive() == (8, b"\x03\xe8"))
    check("the connection ends", first.receive() == (None, b""))
    for name, code, sending in [
        ("unmasked frames", 1002, frame(1, b"x", masked=False)),
        ("bad text", (1002, 1007), frame(1, b"\xff")),
        ("stray continuations", 1002, frame(0, b"x")),
        ("huge messages", 1009, b"\x82\xff" + (1 << 40).to_bytes(8, "big")
         + b"abcd"),
    ]:
        peer = WebSocket(server.port, path)
        peer.receive()
        peer.socket.sendall(sending)
        opcode, payload = peer.receive()
        codes = code if isinstance(code, tuple) else (code,)
        sent = int.from_bytes(payload[:2], "big")
        refused = opcode == 8 and sent in codes
        check(f"{name} are refused", refused, (opcode, payload))
    evil = WebSocket(server.port, path, "https://evil.example")
    check("foreign pages are refused", evil.status == 403)
    own = WebSocket(server.port, path, f"http://{HOST}:{server.port}")
    check("own pages are accepted", own.status == 101)
    check("plain requests are told", server.call("GET", path)[0] == 426)
    return peers[1]


def resident_mb(process):
    """Returns the memory that a process uses, in megabytes."""
    status = pathlib.Path(f"/proc/{process.pid}/status").read_text()
    return int(re.search(r"VmRSS:\s+(\d+)", status)[1]) // 1024


def send_ahead(peer, message, total, received):
    """Sends echoes and stays about 6 MB ahead of the reader.

    Args:
        peer: The connection.
        message: The encoded frame.
        total: How often to send it.
        received: One number, the bytes that the reader has taken.
    """
    for i in range(total):
        while i * len(message) - received[0] > 6_400_000:
            time.sleep(0.0005)
        peer.socket.sendall(message)


def check_slow_reader(server):
    """Checks that a client that never catches up costs no memory.

    The client echoes 400 MB and leaves 6 MB unread until the end, which is
    more than the buffers of the system hold.
    """
    total = 2000
    peer = WebSocket(server.port, "/rooms/slow/socket", window=65536)
    peer.receive()
    message = frame(2, bytes(200_000))
    before = resident_mb(server.process)
    received = [0]
    sender = threading.Thread(
        target=send_ahead,
        args=(peer, message, total, received),
        daemon=True,
    )
    sender.start()
    time.sleep(0.5)
    for _ in range(total - 32):
        received[0] += len(peer.receive()[1])
        time.sleep(0.0005)
    grown = resident_mb(server.process) - before
    check("slow clients cost little memory", grown < 50, f"{grown} MB")
    peer.socket.shutdown(socket.SHUT_RDWR)
    sender.join(10)


def read_event(stream):
    """Reads one server-sent event as a dictionary, without heartbeats."""
    event = {}
    while (line := stream.readline().decode()) not in ("\n", "\r\n", ""):
        name, _, value = line.rstrip("\r\n").partition(":")
        value = value.removeprefix(" ")
        if name and value:
            event[name] = value
    return event or read_event(stream)


def curl(*args):
    """Runs curl quietly and returns its output."""
    return subprocess.run(
        ["curl", "-s", "--noproxy", "*", "-m", "15", *args],
        capture_output=True,
        text=True,
        check=False,
    ).stdout


def create_certificate(folder):
    """Creates a certificate for ``localhost`` and an authority for it.

    Returns:
        The paths of the certificate, its key and the authority.
    """
    chain, key = f"{folder}/chain.pem", f"{folder}/key.pem"
    root, root_key = f"{folder}/root.pem", f"{folder}/root-key.pem"
    common = [
        "openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt",
        "ec_paramgen_curve:prime256v1", "-nodes", "-days", "2",
    ]
    for options in [
        ["-subj", "/CN=Test", "-keyout", root_key, "-out", root],
        [
            "-subj", "/CN=localhost", "-CA", root, "-CAkey", root_key,
            "-addext", "subjectAltName=DNS:localhost",
            "-addext", "basicConstraints=critical,CA:FALSE",
            "-keyout", key, "-out", chain,
        ],
    ]:
        subprocess.run([*common, *options], check=True, capture_output=True)
    return chain, key, root


def check_encrypted(program, folder):
    """Checks TLS with HTTP/1.1 and HTTP/2, and HTTP/2 without TLS."""
    chain, key, root = create_certificate(folder)
    show = ["-w", " %{http_version} %{http_code}"]
    form = ["-d", "name=ada"]
    trust = ["--cacert", root]
    with Server(program, chain, key) as server:
        url = f"https://localhost:{server.port}"
        out = curl(*show, *trust, *form, f"{url}/login")
        check("HTTPS works", out == "Hello, ada! 1.1 200", out)
        out = curl("-N", "-m", "1", *trust, f"{url}/rooms/a/events")
        check("streams work over TLS", "event: ready" in out, out)
    for name, extra, options, scheme in [
        ("HTTP/2 over TLS", [chain, key], ["--http2", *trust], "https"),
        ("HTTP/2 without TLS", [], ["--http2-prior-knowledge"], "http"),
    ]:
        with Server(program, "http2", *extra) as server:
            url = f"{scheme}://localhost:{server.port}"
            out = curl(*show, *options, *form, f"{url}/login")
            check(f"{name} works", out == "Hello, ada! 2 200", out)
            many = [f"{url}/health/live"] * 30
            out = curl("-Z", *options, *many)
            check(f"{name} is multiplexed", out.count("ok") == 30, out)
            out = curl("-I", *options, f"{url}/static/index.html")
            size = (PUBLIC / "index.html").stat().st_size
            check(
                f"{name} answers HEAD",
                re.findall(r"content-length: (\d+)", out) == [str(size)],
                out,
            )
            out = curl(*show, *options, f"{url}/rooms/a/events")
            check(f"{name} refuses streams", out.endswith("2 503"), out)
            if extra:
                out = curl(*show, "--http1.1", *trust, *form, f"{url}/login")
                old = out == "Hello, ada! 1.1 200"
                check(f"{name} falls back to HTTP/1.1", old, out)


def main():
    """Runs every check.

    Returns:
        The exit status: 0 when all checks hold.
    """
    program = os.path.abspath(sys.argv[1])
    with Server(program) as server:
        login = check_requests(server)
        peer = check_sockets(server, login)
    with Server(program) as other:
        check_slow_reader(other)
    goodbye = peer.receive()
    check("sockets hear the end", goodbye[:1] == (8,), goodbye)
    check("jobs are run", server.log.count("Job notify") == 26)
    check("requests are logged", "POST /login 200" in server.log)
    check("the end is announced", server.log.endswith("Stopped\n"))
    with tempfile.TemporaryDirectory() as folder:
        check_encrypted(program, folder)
    print(f"{len(FAILURES)} failed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
