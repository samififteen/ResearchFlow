"""End-to-end smoke test against a running API server.

Usage:
    python scripts/smoke_pipeline.py [--base http://127.0.0.1:8000] [--depth quick]

Creates (or reuses) a demo account, starts a research session and waits for it
to finish, printing the resulting metrics. Useful for local verification and
for checking a deployment after release.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
import uuid

DEMO_PASSWORD = "demo-password-123"


def call(base: str, method: str, path: str, body: dict | None = None, token: str | None = None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(f"{base}{path}", data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = response.read()
            return response.status, json.loads(payload) if payload else None
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--depth", default="quick", choices=["quick", "standard", "deep"])
    parser.add_argument("--question", default="How effective is retrieval-augmented generation at reducing hallucination in production systems?")
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()

    email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
    status, payload = call(
        args.base,
        "POST",
        "/api/auth/register",
        {"email": email, "password": DEMO_PASSWORD, "full_name": "Smoke Test"},
    )
    if status != 201:
        print(f"register failed: {status} {payload}")
        return 1
    token = payload["access_token"]

    status, meta = call(args.base, "GET", "/api/meta")
    print(f"meta: demo_mode={meta['providers']['demo_mode']} llm={meta['providers']['llm_provider']}")

    status, session = call(
        args.base,
        "POST",
        "/api/research/start",
        {
            "question": args.question,
            "depth": args.depth,
            "agent_count": 3,
            "preferred_sources": ["Peer-reviewed papers"],
            "time_budget_seconds": 240,
        },
        token,
    )
    if status != 201:
        print(f"start failed: {status} {session}")
        return 1
    session_id = session["id"]
    print(f"session {session_id} created")

    started = time.time()
    snapshot = None
    while time.time() - started < args.timeout:
        _, snapshot = call(args.base, "GET", f"/api/research/{session_id}", token=token)
        current = snapshot["session"]
        print(f"  {current['status']:<12} {current['progress']:>3}% · {current['stage']}")
        if current["status"] in {"completed", "failed", "cancelled"}:
            break
        time.sleep(3)

    if not snapshot:
        print("no snapshot received")
        return 1
    current = snapshot["session"]
    if current["status"] != "completed":
        print(f"pipeline did not complete: {current['status']} ({current.get('error')})")
        return 1

    print("\n--- results ---")
    print(f"duration      : {time.time() - started:.1f}s")
    print(f"sources       : {current['sources_count']}")
    print(f"claims        : {current['claims_count']}")
    print(f"demo mode     : {current['demo_mode']}")
    agent_summary = ", ".join(f"{agent['name']}={agent['status']}" for agent in snapshot["agents"])
    print(f"agents        : {agent_summary}")

    status, report = call(args.base, "GET", f"/api/research/{session_id}/report", token=token)
    if status != 200:
        print(f"report missing: {status} {report}")
        return 1
    citations = {int(part.strip("[]")) for part in report["content_md"].split() if part.startswith("[") and part.strip("[]").isdigit()}
    print(f"report words  : {report['word_count']}")
    print(f"citations     : {len(citations)} unique, max={max(citations) if citations else 0} of {current['sources_count']} sources")
    print(f"quality       : {current['quality']['score']}/100 passed={current['quality']['passed']}")

    export_request = urllib.request.Request(f"{args.base}/api/reports/{report['id']}/export?format=markdown")
    export_request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(export_request, timeout=30) as export_response:
        exported = export_response.read().decode()
    print(f"markdown export: HTTP 200, {len(exported.splitlines())} lines")
    print("\nPASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
