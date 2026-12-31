#!/usr/bin/env python3
"""Smoke-test a running HelpDesk ticketing API instance.

Checks the liveness, readiness, info, and ticket-stats endpoints and
reports a clear pass or fail per endpoint. Uses only the Python standard
library, so it runs on a support workstation or in CI with no installs.

Usage:
    python3 scripts/smoke_test.py --base-url http://localhost:8081

Exit code is 0 when every check passes and 1 otherwise, so the script
can gate a deployment step or a runbook checklist.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable
from urllib.parse import urlparse

# An opener takes (url, timeout_seconds) and returns (status, body_bytes).
Opener = Callable[[str, float], "tuple[int, bytes]"]


@dataclass(frozen=True)
class Check:
    name: str
    path: str
    # Optional key/value pair the JSON body must contain.
    expect_key: str | None = None
    expect_value: str | None = None


@dataclass(frozen=True)
class Result:
    name: str
    url: str
    ok: bool
    detail: str


CHECKS = (
    Check("liveness", "/health/live", "status", "alive"),
    Check("readiness", "/health/ready"),
    Check("api info", "/api/info", "name", "HelpDesk Cloud"),
    Check("ticket stats", "/api/tickets/stats"),
)


def default_opener(url: str, timeout: float) -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def normalize_base_url(base_url: str) -> str:
    parsed = urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(
            f"base URL must look like http://host:port, got {base_url!r}"
        )
    return base_url.rstrip("/")


def run_check(base_url: str, check: Check, opener: Opener, timeout: float) -> Result:
    url = base_url + check.path
    try:
        status, body = opener(url, timeout)
    except (urllib.error.URLError, OSError, TimeoutError) as error:
        return Result(check.name, url, False, f"request failed: {error}")
    if status != 200:
        return Result(check.name, url, False, f"expected HTTP 200, got {status}")
    try:
        payload = json.loads(body.decode("utf-8")) if body else {}
    except (UnicodeDecodeError, json.JSONDecodeError):
        return Result(check.name, url, False, "response was not valid JSON")
    if check.expect_key is not None:
        actual = payload.get(check.expect_key) if isinstance(payload, dict) else None
        if actual != check.expect_value:
            return Result(
                check.name,
                url,
                False,
                f"expected {check.expect_key}={check.expect_value!r}, got {actual!r}",
            )
    return Result(check.name, url, True, "HTTP 200")


def run_checks(
    base_url: str, opener: Opener = default_opener, timeout: float = 5.0
) -> list[Result]:
    base = normalize_base_url(base_url)
    return [run_check(base, check, opener, timeout) for check in CHECKS]


def main(argv: list[str] | None = None, opener: Opener = default_opener) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--base-url",
        default="http://localhost:8081",
        help="Base URL of the running API (default: http://localhost:8081)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Per-request timeout in seconds (default: 5)",
    )
    args = parser.parse_args(argv)
    try:
        results = run_checks(args.base_url, opener=opener, timeout=args.timeout)
    except ValueError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    for result in results:
        label = "PASS" if result.ok else "FAIL"
        print(f"{label}  {result.name:<14} {result.url}  ({result.detail})")
    failed = [r for r in results if not r.ok]
    if failed:
        print(f"\n{len(failed)} of {len(results)} checks failed.")
        return 1
    print(f"\nAll {len(results)} checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
