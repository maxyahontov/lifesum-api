"""mitmproxy addon: saves the Lifesum bearer token seen in the app's traffic.

    mitmdump --mode wireguard -s tools/mitm_token.py "~d lifesum"

Writes the latest token to ./lifesum_token.txt (permissions 600) and prints its
expiry - never the token itself.
"""
import base64
import json
import os
import time

from mitmproxy import http

OUT = os.environ.get("LIFESUM_TOKEN_FILE", "lifesum_token.txt")
_last = None


def request(flow: http.HTTPFlow) -> None:
    global _last
    if "lifesum.com" not in flow.request.pretty_host:
        return
    auth = flow.request.headers.get("authorization", "")
    if not auth.startswith("Bearer ") or auth[7:] == _last:
        return
    _last = auth[7:]
    fd = os.open(OUT, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(_last)
    try:
        p = _last.split(".")[1]
        p += "=" * (-len(p) % 4)
        exp = json.loads(base64.urlsafe_b64decode(p))["exp"]
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(exp))
    except Exception:
        when = "unknown"
    print(f"[lifesum] token saved to {OUT}, expires {when}")
