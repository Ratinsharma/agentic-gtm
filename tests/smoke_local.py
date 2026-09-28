"""Local end-to-end smoke test against a real running server.

Not a unit test: this boots the app in a subprocess with real configuration,
drives the HTTP surface the way a pilot user would, and asserts the contract a
stranger will actually meet on first contact — including the two data-subject
endpoints and the out-of-scope refusal path.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ALICE = "smoke@example.com"
ACCESS_CODE = "k7-quiet-marmot-42"
SESSION_SECRET = "0f7c1d94b8a35e6f2c90d4b7a1e8f35c2d6b0a49"
OBJECTION = {"objection": {"text": "How do we know this is not high-risk?"}}


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def call(port: int, method: str, path: str, body=None, headers=None, cookie=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=data, method=method
    )
    request.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    if cookie:
        request.add_header("Cookie", cookie)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            raw = response.read().decode("utf-8")
            return response.status, (json.loads(raw) if raw else {}), dict(response.headers)
    except urllib.error.HTTPError as error:
        raw = error.read().decode("utf-8")
        return error.code, (json.loads(raw) if raw else {}), dict(error.headers)


def main() -> int:
    port = free_port()
    env = {
        **os.environ,
        "PILOT_ACCESS_CODE": ACCESS_CODE,
        "SESSION_SECRET": SESSION_SECRET,
        "PILOT_EMAILS": ALICE,
        "OBJECTION_COPILOT_ENABLED": "true",
        "LOG_LEVEL": "WARNING",
        "PORT": str(port),
        "HOST": "127.0.0.1",
    }
    server = subprocess.Popen(
        [sys.executable, "-m", "orchestrator.web_app"],
        cwd=REPO,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    checks: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, ok, detail))

    try:
        deadline = time.time() + 30
        ready = None
        while time.time() < deadline:
            if server.poll() is not None:
                print("server exited:", (server.stdout.read() if server.stdout else ""))
                return 1
            try:
                ready = call(port, "GET", "/readyz")
                if ready[0] in (200, 503):
                    break
            except OSError:
                time.sleep(0.2)
        assert ready is not None, "server never answered"
        record("readyz reports ready", ready[0] == 200, json.dumps(ready[1]))

        status, body, _ = call(port, "GET", "/healthz")
        record("healthz is liveness-only 200", status == 200, f"{status} {body}")

        status, _, _ = call(port, "GET", "/v1/objections")
        record("anonymous read is 401", status == 401, str(status))

        status, body, headers = call(
            port, "POST", "/v1/auth/login",
            {"email": ALICE, "access_code": ACCESS_CODE},
        )
        record("login succeeds", status == 200, f"{status} {body}")
        cookie = headers.get("Set-Cookie", "").split(";", 1)[0]
        csrf = body.get("csrf_token", "")

        status, body, _ = call(port, "GET", "/v1/auth/me", cookie=cookie)
        record("session survives a page load", status == 200 and body.get("csrf_token") == csrf)

        key = str(uuid.uuid4())
        status, first, _ = call(
            port, "POST", "/v1/objections", OBJECTION,
            {"X-CSRF-Token": csrf, "Idempotency-Key": key}, cookie,
        )
        record("objection drafted", status == 202, f"{status}")
        run_id = first.get("run_id", "")
        record(
            "draft names its citation and counsel state",
            bool(first.get("sources")) and first["sources"][0].get("counsel_status") == "pending",
        )
        record(
            "advisory explains the uncalibrated score",
            "score_is_uncalibrated" in first.get("quality", {}).get("advisory_reasons", []),
        )

        status, replay, headers = call(
            port, "POST", "/v1/objections", OBJECTION,
            {"X-CSRF-Token": csrf, "Idempotency-Key": key}, cookie,
        )
        record(
            "replay returns the original run",
            status == 202 and replay.get("run_id") == run_id
            and headers.get("Idempotent-Replay") == "true",
        )

        status, conflict, _ = call(
            port, "POST", "/v1/objections",
            {"objection": {"text": "What are the penalties for this"}},
            {"X-CSRF-Token": csrf, "Idempotency-Key": key}, cookie,
        )
        record("reused key with a new body is 409", status == 409, str(status))

        status, refused, _ = call(
            port, "POST", "/v1/objections",
            {"objection": {"text": "What is your pricing for a 50-seat team?"}},
            {"X-CSRF-Token": csrf, "Idempotency-Key": str(uuid.uuid4())}, cookie,
        )
        record(
            "out-of-scope question is refused, not answered",
            status == 422 and refused.get("code") == "UNSUPPORTED_OBJECTION",
            f"{status} {refused.get('code')}",
        )

        status, body, _ = call(port, "GET", "/v1/account/export", cookie=cookie)
        record(
            "Art. 15 export returns the user's own data",
            status == 200 and body.get("email") == ALICE and bool(body.get("runs")),
            f"{status}",
        )

        status, _, _ = call(port, "GET", f"/v1/objections/{run_id}", cookie=cookie)
        record("own run is readable", status == 200, str(status))
        status, other, _ = call(
            port, "POST", "/v1/auth/login",
            {"email": "nobody@example.com", "access_code": ACCESS_CODE},
        )
        record("uninvited address is refused", status == 401, f"{status} {other.get('code')}")

        status, body, _ = call(
            port, "DELETE", "/v1/account", None, {"X-CSRF-Token": csrf}, cookie
        )
        record("Art. 17 erasure deletes the run", status == 200 and body.get("deleted_runs", 0) >= 1)
        status, _, _ = call(port, "GET", "/v1/objections", cookie=cookie)
        record("session is closed after erasure", status == 401, str(status))

        status, body, _ = call(port, "GET", "/v1/auth/me")
        record("unauthenticated is still 401", status == 401, str(status))
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:  # pragma: no cover - defensive
            server.kill()

    width = max(len(name) for name, _, _ in checks)
    failures = 0
    for name, ok, detail in checks:
        failures += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'}  {name.ljust(width)}  {detail if not ok else ''}")
    print(f"\n{len(checks) - failures}/{len(checks)} smoke checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
