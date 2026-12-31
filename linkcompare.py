#!/usr/bin/env python3
"""Compare network reachability and response times using Python's standard library."""
from __future__ import annotations

import argparse
import datetime as dt
import http.client
import json
import math
from pathlib import Path
import socket
import statistics
import sys
import time
from urllib.parse import urlsplit, urlunsplit

VERSION = "0.2.0"
DEFAULT_TARGETS = ("https://example.com/", "https://www.iana.org/")


def normalize_target(raw):
    raw = raw.strip()
    if "://" not in raw:
        raw = "https://" + raw
    p = urlsplit(raw)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError(f"Expected an HTTP(S) URL: {raw!r}")
    if p.username or p.password or p.query or p.fragment:
        raise ValueError("Targets must not contain credentials, query strings or fragments")
    _ = p.port  # validates the port
    return urlunsplit((p.scheme, p.netloc, p.path or "/", "", ""))


def ms(start):
    return round((time.monotonic() - start) * 1000, 2)


def probe(target, timeout):
    p = urlsplit(target)
    port = p.port or (443 if p.scheme == "https" else 80)
    row = {"target": target, "dns_ms": None, "connect_ms": None,
           "response_ms": None, "http_status": None, "error_stage": None,
           "error_type": None}
    conn = None
    stage = "dns"
    try:
        start = time.monotonic()
        socket.getaddrinfo(p.hostname, port, type=socket.SOCK_STREAM)
        row["dns_ms"] = ms(start)

        stage = "connect"
        conn_cls = http.client.HTTPSConnection if p.scheme == "https" else http.client.HTTPConnection
        conn = conn_cls(p.hostname, port=port, timeout=timeout)
        start = time.monotonic()
        conn.connect()
        row["connect_ms"] = ms(start)

        stage = "http"
        start = time.monotonic()
        conn.request("HEAD", p.path or "/", headers={"User-Agent": f"LinkCompare/{VERSION}",
                                                     "Connection": "close"})
        response = conn.getresponse()
        row["response_ms"] = ms(start)
        row["http_status"] = response.status
        response.close()
    except (OSError, http.client.HTTPException, UnicodeError, ValueError) as error:
        row["error_stage"] = stage
        row["error_type"] = type(error).__name__
    finally:
        if conn:
            conn.close()
    return row


def median(values):
    return round(statistics.median(values), 2) if values else None


def percentile(values, proportion):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * proportion) - 1)]


def summarize(rows, targets):
    output = {}
    for target in targets:
        group = [r for r in rows if r["target"] == target]
        count = len(group)
        responses = [r for r in group if r["http_status"] is not None]
        good = [r for r in responses if 200 <= r["http_status"] < 400]
        timings = [r["response_ms"] for r in responses]
        output[target] = {
            "samples": count,
            "http_response_pct": round(100 * len(responses) / count, 1) if count else None,
            "http_2xx_3xx_pct": round(100 * len(good) / count, 1) if count else None,
            "median_dns_ms": median([r["dns_ms"] for r in group if r["dns_ms"] is not None]),
            "median_connect_ms": median([r["connect_ms"] for r in group if r["connect_ms"] is not None]),
            "median_response_ms": median(timings),
            "p95_response_ms": percentile(timings, .95),
            "errors": {stage: sum(r["error_stage"] == stage for r in group)
                       for stage in ("dns", "connect", "http")},
            "statuses": {str(code): sum(r["http_status"] == code for r in responses)
                         for code in sorted({r["http_status"] for r in responses})},
        }
    return output


def make_report(label, targets, samples, timeout, interval):
    rows = []
    for i in range(samples):
        for target in targets:
            row = probe(target, timeout)
            rows.append(row)
            result = row["http_status"] if row["http_status"] is not None else row["error_stage"]
            print(f"[{i+1}/{samples}] {target} : {result}", file=sys.stderr)
        if i + 1 < samples:
            time.sleep(interval)
    return {"schema": 1, "version": VERSION, "label": label,
            "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "settings": {"samples": samples, "timeout": timeout, "interval": interval},
            "targets": targets, "rows": rows, "summary": summarize(rows, targets)}


def read_report(path):
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    if report.get("schema") != 1:
        raise ValueError("Unsupported report schema")
    return report


def fmt(value, unit=""):
    return "—" if value is None else f"{value:g}{unit}"


METRICS = (
    ("http_response_pct", "HTTP response", "%"),
    ("http_2xx_3xx_pct", "HTTP 2xx/3xx", "%"),
    ("median_dns_ms", "DNS median", "ms"),
    ("median_connect_ms", "Connect median", "ms"),
    ("median_response_ms", "Response median", "ms"),
    ("p95_response_ms", "Response p95", "ms"),
)


def show(report):
    print(f'{report["label"]} | {report["created_utc"]}')
    for target, result in report["summary"].items():
        print(f"\n{target} ({result['samples']} probes)")
        for key, name, unit in METRICS:
            print(f"  {name:<20} {fmt(result[key], unit)}")
        print(f'  HTTP statuses: {result["statuses"]}; errors: {result["errors"]}')


def compare(first, second):
    if first["settings"] != second["settings"]:
        print("Warning: probe settings differ; interpret differences cautiously.")
    common = [t for t in first["targets"] if t in second["targets"]]
    if not common:
        raise ValueError("The reports have no targets in common")
    if set(first["targets"]) != set(second["targets"]):
        print("Only common targets are compared.")
    print(f'{first["label"]} → {second["label"]} (second minus first)')
    for target in common:
        print(f"\n{target}")
        print(f"{'Metric':<20} {'First':>12} {'Second':>12} {'Change':>12}")
        for key, name, unit in METRICS:
            a = first["summary"][target][key]
            b = second["summary"][target][key]
            change = "—" if a is None or b is None else f"{b-a:+.1f}{'pp' if unit == '%' else unit}"
            print(f"{name:<20} {fmt(a, unit):>12} {fmt(b, unit):>12} {change:>12}")
    print("\nChanges are descriptive, not a statistically controlled speed test.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    subs = parser.add_subparsers(dest="command", required=True)
    p = subs.add_parser("probe", help="collect a report for the current connection")
    p.add_argument("--label", required=True, help="a non-sensitive connection label")
    p.add_argument("--target", action="append", help="HTTP(S) URL or hostname; repeat for more")
    p.add_argument("--samples", type=int, default=5)
    p.add_argument("--timeout", type=float, default=5.0)
    p.add_argument("--interval", type=float, default=2.0)
    p.add_argument("--out", type=Path, required=True, help="new JSON report path")
    s = subs.add_parser("show", help="inspect a recorded report")
    s.add_argument("report", type=Path)
    c = subs.add_parser("compare", help="compare two recorded reports")
    c.add_argument("before", type=Path)
    c.add_argument("after", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "probe":
            if not 1 <= args.samples <= 100:
                parser.error("--samples must be between 1 and 100")
            if not math.isfinite(args.timeout) or not .1 <= args.timeout <= 60:
                parser.error("--timeout must be between 0.1 and 60 seconds")
            if not math.isfinite(args.interval) or not .5 <= args.interval <= 300:
                parser.error("--interval must be between 0.5 and 300 seconds")
            targets = list(dict.fromkeys(normalize_target(t) for t in (args.target or DEFAULT_TARGETS)))
            if len(targets) > 10:
                parser.error("Choose at most 10 targets")
            if args.out.exists():
                raise ValueError(f"Output already exists: {args.out}")
            report = make_report(args.label, targets, args.samples, args.timeout, args.interval)
            with args.out.open("x", encoding="utf-8") as file:
                json.dump(report, file, ensure_ascii=False, indent=2)
                file.write("\n")
            show(report)
            print(f"\nSaved: {args.out}")
        elif args.command == "show":
            show(read_report(args.report))
        else:
            compare(read_report(args.before), read_report(args.after))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
