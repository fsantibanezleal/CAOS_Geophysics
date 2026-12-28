"""Check reviewed catalogue links without downloading datasets or inferring rights.

Network checks are opt-in. A reachable URL does not establish byte identity.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from sources import LEDGER, load_ledger  # noqa: E402


def safe_url(url):
    try:
        parsed = urlsplit(url)
        return parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password and parsed.port in (None, 443)
    except (ValueError, TypeError):
        return False


class Redirect(HTTPRedirectHandler):
    max_redirections = 4
    max_repeats = 1

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not safe_url(newurl):
            raise ValueError("redirect is not credential-free HTTPS")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check_link(url, timeout=12):
    if not safe_url(url):
        return {"state": "invalid-url"}
    opener = build_opener(Redirect())
    for method in ("HEAD", "GET"):
        headers = {"User-Agent": "CAOS-Geophysics-source-check/1.0"}
        if method == "GET":
            headers["Range"] = "bytes=0-0"
        try:
            with opener.open(Request(url, headers=headers, method=method), timeout=timeout) as response:
                status = response.status
                return {"state": "reachable" if 200 <= status < 300 else "indeterminate",
                        "http_status": status, "method": method, "final_url": response.url,
                        "byte_identity_verified": False}
        except HTTPError as exc:
            if method == "HEAD" and exc.code in (403, 405, 501):
                continue
            return {"state": "unavailable" if exc.code in (404, 410) else "indeterminate",
                    "http_status": exc.code, "method": method, "byte_identity_verified": False}
        except (OSError, URLError, ValueError) as exc:
            return {"state": "indeterminate", "method": method, "error": type(exc).__name__,
                    "byte_identity_verified": False}
    return {"state": "indeterminate"}


def report(ids=()):
    ledger = load_ledger()
    if set(ids) - set(ledger):
        raise ValueError("Unknown source ID")
    jobs = [(key, field, row[field]) for key, row in ledger.items() if not ids or key in ids
            for field in ("provider_url", "object_url") if row.get(field)]
    def run(job):
        key, field, url = job
        return {"source_id": key, "field": field, "url": url, **check_link(url)}
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(run, jobs))
    return {"schema": "geophysics.source-link-check/v1", "checked_at_utc": datetime.now(timezone.utc).isoformat(),
            "ledger_sha256": hashlib.sha256(LEDGER.read_bytes()).hexdigest(), "links": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-id", action="append", default=[])
    parser.add_argument("--network", action="store_true", required=True, help="Allow HTTPS checks of ledger URLs")
    args = parser.parse_args()
    result = report(args.source_id)
    print(json.dumps(result, indent=2))
    return int(any(row["state"] == "unavailable" for row in result["links"]))


if __name__ == "__main__":
    raise SystemExit(main())
