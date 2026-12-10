"""Deploy index.html to the agent-bench site on Netlify over the REST API.

Needs a Netlify personal access token in NETLIFY_AUTH_TOKEN (or --token-file).
The site must already exist; this uploads a new production deploy.

Usage:
    python tools/deploy_netlify.py --site agent-bench
    python tools/deploy_netlify.py --site agent-bench --token-file %TEMP%\\netlify-token.txt
"""
import argparse
import hashlib
import json
import pathlib
import urllib.request

API = "https://api.netlify.com/api/v1"
PAGE = pathlib.Path(__file__).resolve().parent.parent / "index.html"


def call(method: str, url: str, token: str, body: bytes | None = None, ctype: str = "application/json"):
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"Authorization": "Bearer " + token, "Content-Type": ctype})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    return json.loads(raw) if raw else {}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default="agent-bench", help="Netlify site name or id")
    ap.add_argument("--token-file", help="file holding the token (default: NETLIFY_AUTH_TOKEN)")
    ap.add_argument("--page", default=str(PAGE))
    args = ap.parse_args()

    token = (pathlib.Path(args.token_file).read_text(encoding="utf-8").strip()
             if args.token_file else __import__("os").environ.get("NETLIFY_AUTH_TOKEN", ""))
    if not token:
        raise SystemExit("no token: set NETLIFY_AUTH_TOKEN or pass --token-file")

    page = pathlib.Path(args.page)
    content = page.read_bytes()
    sha = hashlib.sha1(content).hexdigest()

    sites = call("GET", f"{API}/sites", token)
    site = next((s for s in sites if args.site in (s.get("name"), s.get("id"))), None)
    if not site:
        raise SystemExit(f"site {args.site!r} not found")
    if site.get("has_password") or site.get("account_sso_login_context") == "all":
        print("note: the site may still require a login or password for visitors")

    deploy = call("POST", f"{API}/sites/{site['id']}/deploys", token,
                  json.dumps({"files": {"/index.html": sha}}).encode())
    call("PUT", f"{API}/deploys/{deploy['id']}/files/index.html", token, content,
         "application/octet-stream")
    print(f"deployed {sha[:12]} to https://{site['name']}.netlify.app (deploy {deploy['id']})")


if __name__ == "__main__":
    main()
