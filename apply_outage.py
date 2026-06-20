#!/usr/bin/env python3
"""Wire the shared Grant 4-D outage page onto an ngrok deployment.

Converts a public domain into an ngrok **Cloud Endpoint** whose traffic policy
forwards to the app's internal endpoint and, when that's unreachable (server
down / power / internet / app restarting), serves the bilingual outage page from
ngrok's always-up cloud instead of ngrok's generic error.

It is idempotent: run it again any time to update the policy (e.g. after editing
outage.html) — it patches the existing cloud endpoint instead of creating a duplicate.

PREREQUISITES
  - ngrok paid plan (cloud endpoints + custom domains).
  - An ngrok API key in the NGROK_API_KEY env var (Dashboard → Your Profile → API Keys).
    Never commit it.
  - The app's ngrok agent serves an INTERNAL endpoint (see --internal-url). On the
    agent, run:  ngrok http <PORT> --url=https://<name>.internal

USAGE
  export NGROK_API_KEY=...                       # do NOT hard-code
  # one app:
  python3 apply_outage.py --domain app.example.com --internal-url https://app.internal
  # many apps from a registry (JSON list of {domain, internal_url}):
  python3 apply_outage.py --from apps.json

After it runs, point the app's agent at the internal URL and restart it (the script
prints the exact reminder). See README.md for the full walkthrough + verification.
"""

from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import urllib.error
import urllib.request

API = "https://api.ngrok.com"
HERE = os.path.dirname(os.path.abspath(__file__))


def _ssl_context() -> ssl.SSLContext:
    """Use certifi's CA bundle if available — avoids the 'CERTIFICATE_VERIFY_FAILED'
    that python.org Python on macOS throws when its certs aren't installed."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _api(method: str, path: str, key: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        API + path, data=data, method=method,
        headers={
            "Authorization": "Bearer " + key,
            "Ngrok-Version": "2",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, context=_ssl_context()) as r:
            txt = r.read().decode()
            return json.loads(txt) if txt else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode()
        raise SystemExit(f"ngrok API {method} {path} failed ({e.code}):\n{detail}")
    except urllib.error.URLError as e:
        if "CERTIFICATE_VERIFY" in str(e.reason):
            raise SystemExit(
                "TLS certificate verification failed. Fix one of:\n"
                "  • pip install certifi   (this script will then use it), or\n"
                "  • on macOS python.org builds, run "
                "'/Applications/Python 3.x/Install Certificates.command'"
            )
        raise SystemExit(f"Network error calling ngrok API: {e.reason}")


def build_policy(internal_url: str, domain: str) -> dict:
    """forward-internal (on_error: continue) → custom-response with the outage page."""
    html = open(os.path.join(HERE, "outage.html"), encoding="utf-8").read()
    html = html.replace("__DOMAIN__", domain)
    return {
        "on_http_request": [
            {
                "actions": [
                    {"type": "forward-internal",
                     "config": {"url": internal_url, "on_error": "continue"}},
                    {"type": "custom-response",
                     "config": {
                         "status_code": 503,
                         "headers": {
                             "content-type": "text/html; charset=utf-8",
                             "retry-after": "30",
                         },
                         "body": html,
                     }},
                ]
            }
        ]
    }


def find_cloud_endpoint(domain: str, key: str) -> dict | None:
    url = f"https://{domain}"
    path = "/endpoints"
    while path:
        page = _api("GET", path, key)
        for ep in page.get("endpoints", []):
            if ep.get("type") == "cloud" and ep.get("url") == url:
                return ep
        nxt = page.get("next_page_uri")
        path = nxt.replace(API, "") if nxt else None
    return None


def apply_one(domain: str, internal_url: str, key: str) -> None:
    policy = json.dumps(build_policy(internal_url, domain))
    existing = find_cloud_endpoint(domain, key)
    if existing:
        _api("PATCH", f"/endpoints/{existing['id']}", key, {"traffic_policy": policy})
        print(f"✓ updated cloud endpoint for {domain}  (id={existing['id']}) → {internal_url}")
    else:
        ep = _api("POST", "/endpoints", key, {
            "type": "cloud",
            "url": f"https://{domain}",
            "bindings": ["public"],
            "traffic_policy": policy,
            "description": f"{domain} — Grant 4-D cloud endpoint w/ outage page",
        })
        print(f"✓ created cloud endpoint for {domain}  (id={ep.get('id')}) → {internal_url}")
    print(f"  ↳ make sure this app's ngrok agent runs:  "
          f"ngrok http <PORT> --url={internal_url}   (then restart the agent)")


def main() -> None:
    ap = argparse.ArgumentParser(description="Wire the Grant 4-D outage page onto an ngrok deployment.")
    ap.add_argument("--domain", help="public domain, e.g. app.grant4dfarms.com")
    ap.add_argument("--internal-url", help="internal endpoint the agent serves, e.g. https://app.internal")
    ap.add_argument("--from", dest="registry", help="JSON file: list of {domain, internal_url}")
    ap.add_argument("--api-key", help="ngrok API key (else uses $NGROK_API_KEY)")
    args = ap.parse_args()

    key = args.api_key or os.environ.get("NGROK_API_KEY")
    if not key:
        sys.exit("Set NGROK_API_KEY (or pass --api-key). Get one at Dashboard → Your Profile → API Keys.")

    if args.registry:
        apps = json.load(open(args.registry))
        if not isinstance(apps, list):
            sys.exit("Registry must be a JSON list of {domain, internal_url}.")
        for a in apps:
            apply_one(a["domain"], a["internal_url"], key)
    elif args.domain and args.internal_url:
        apply_one(args.domain, args.internal_url, key)
    else:
        sys.exit("Provide --domain and --internal-url, or --from apps.json")


if __name__ == "__main__":
    main()
