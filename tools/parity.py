"""Compare the HTTP behaviour of a Ferrocrit app with its Siderite original.

Every case is sent to both servers. A case passes when status, media type
and body agree; JSON bodies are compared by value, not by key order.
Start both Todo servers on empty databases, so that ids line up.
"""

import argparse
import http.client
import json
import sys
from dataclasses import dataclass
from urllib.parse import urlsplit

JSON = "application/json"


@dataclass(frozen=True)
class Case:
    """One request of a suite.

    Attributes:
        method: HTTP method.
        path: Request target, including the query string.
        body: Request body, or None.
        content_type: Content type sent with a body, or None.
    """

    method: str
    path: str
    body: str | None = None
    content_type: str | None = JSON


@dataclass(frozen=True)
class Reply:
    """The comparable parts of a response.

    Attributes:
        status: HTTP status code.
        media_type: Content type without parameters.
        body: Decoded JSON for JSON media types, else the text.
        allow: The Allow header, as a sorted tuple of methods.
    """

    status: int
    media_type: str
    body: object
    allow: tuple[str, ...]


HELLO = [
    Case("GET", "/"),
    Case("HEAD", "/"),
    Case("GET", "/hello/world"),
    Case("GET", "/hello/a%20b"),
    Case("GET", "/hello/caf%C3%A9?shout=1"),
    Case("GET", "/hello/bob?shout=yes"),
    Case("GET", "/hello/bob?shout=off"),
    Case("GET", "/hello/bob?shout=maybe"),
    Case("GET", "/hello/bob?shout="),
    Case("GET", "/hello/bob?other=1"),
    Case("GET", "/nope"),
    Case("POST", "/", "{}"),
    Case("DELETE", "/echo"),
    Case("POST", "/echo", '{"message":"hi"}'),
    Case("POST", "/echo", '{"message":"h\\u00e9 \\"q\\"","x":1}'),
    Case("POST", "/echo", '{"message":5}'),
    Case("POST", "/echo", '{"message":null}'),
    Case("POST", "/echo", "{}"),
    Case("POST", "/echo", "[1]"),
    Case("POST", "/echo", "null"),
    Case("POST", "/echo", '{"message":"hi"}', None),
    Case("POST", "/echo", '{"message":"hi"}', "text/plain"),
    Case("POST", "/echo", '{"message":"hi"}', "application/vnd.x+json"),
    Case("GET", "/openapi.json"),
    Case("GET", "/docs"),
    Case("GET", "/redoc"),
]

# Malformed JSON: parsers word their messages differently, so only the
# status, location and code are compared.
BAD_JSON = [
    Case("POST", "/echo", "{"),
    Case("POST", "/echo", ""),
    Case("POST", "/echo", '{"message":"hi"} x'),
    Case("POST", "/echo", r'{"message":"\ud800"}'),
    Case("POST", "/echo", r'{"message":"\ude00\ud83d"}'),
]

TODO = [
    Case("GET", "/health"),
    Case("GET", "/todos"),
    Case("GET", "/todos/1"),
    Case("GET", "/todos/999999"),
    Case("GET", "/todos/-5"),
    Case("POST", "/todos", '{"title":"parity"}'),
    Case("POST", "/todos", '{"title":""}'),
    Case("POST", "/todos", json.dumps({"title": "x" * 281})),
    Case("POST", "/todos", json.dumps({"title": "é" * 280})),
    Case("POST", "/todos", "{}"),
    Case("GET", "/todos"),
    Case("PUT", "/todos/1", "{}"),
    Case("GET", "/openapi.json"),
]

# axum's own message for an unparsable path segment is not reproduced.
BAD_PATH = [Case("GET", "/todos/abc")]

SUITES = {"hello": (HELLO, BAD_JSON), "todo": (TODO, BAD_PATH)}


def send(base: str, case: Case) -> Reply:
    """Send one case.

    Args:
        base: Server URL, such as http://127.0.0.1:8000.
        case: The request.

    Returns:
        The comparable parts of the response.
    """
    conn = http.client.HTTPConnection(urlsplit(base).netloc, timeout=10)
    headers = {}
    if case.body is not None and case.content_type:
        headers["Content-Type"] = case.content_type
    body = None if case.body is None else case.body.encode()
    try:
        conn.request(case.method, case.path, body, headers)
        response = conn.getresponse()
        text = response.read().decode()
    finally:
        conn.close()
    media = (response.getheader("Content-Type") or "").split(";")[0]
    allow = response.getheader("Allow") or ""
    methods = tuple(sorted(m.strip() for m in allow.split(",") if m))
    is_json = media.endswith("json") and text
    # The greeting names its framework; everything else must match.
    text = text.replace("Hello, siderite!", "Hello, ferrocrit!")
    return Reply(
        response.status, media, json.loads(text) if is_json else text, methods
    )


def without_messages(reply: Reply) -> tuple:
    """Reduce a validation problem to its status, locations and codes.

    Args:
        reply: A 422 response.

    Returns:
        A comparable tuple that ignores wording.
    """
    body = reply.body if isinstance(reply.body, dict) else {}
    errors = body.get("errors") or []
    located = [(tuple(e["location"]), e["code"]) for e in errors]
    return reply.status, reply.media_type, located


def run(siderite: str, ferrocrit: str, suite: str) -> int:
    """Compare every case of a suite and print a report.

    Args:
        siderite: Base URL of the original.
        ferrocrit: Base URL of the port.
        suite: Key of SUITES.

    Returns:
        The number of cases that differ.
    """
    exact, loose = SUITES[suite]
    different = 0
    for case in [*exact, *loose]:
        want, got = send(siderite, case), send(ferrocrit, case)
        same = want == got
        if case in loose:
            same = without_messages(want) == without_messages(got)
        different += not same
        label = f"{case.method} {case.path} {(case.body or '')[:40]}"
        print(f"{'same' if same else 'DIFF'}  {label}")
        if not same:
            print(f"  siderite: {want}\n  ferrocrit: {got}")
    total = len(exact) + len(loose)
    print(f"{suite}: {total - different}/{total} cases agree")
    return different


def main() -> int:
    """Parse arguments and run one suite.

    Returns:
        Process exit status: 0 when every case agrees.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=sorted(SUITES))
    parser.add_argument("--siderite", required=True, help="original URL")
    parser.add_argument("--ferro", required=True, help="port URL")
    args = parser.parse_args()
    return 1 if run(args.siderite, args.ferro, args.suite) else 0


if __name__ == "__main__":
    sys.exit(main())
