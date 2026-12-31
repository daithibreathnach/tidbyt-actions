"""
One-time Strava sign-in for the strava card. Run it yourself, on your own computer:

  python tools/strava_connect.py

It asks for the Client ID and Client Secret from https://www.strava.com/settings/api,
opens Strava so you can press Authorize, and stores the three values as GitHub Secrets.
Nothing is shown on screen or written to disk. The card can only read rides.
"""
import getpass
import http.server
import json
import secrets
import subprocess
import sys
import urllib.parse
import urllib.request
import webbrowser

REPO = "daithibreathnach/tidbyt-actions"
PORT = 8721
STRAVA = "https://www.strava.com"


def wait_for_code(state):
    """Strava sends the browser back to this computer with a one-time code."""
    got = {}

    class Reply(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            ours = q.get("state") == state
            if ours:
                got.update(q)
            self.send_response(200 if ours else 404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab and go back to the terminal." if ours else b"")

        def log_message(self, *args):
            pass                                                  # the address holds the code: keep it off screen

    with http.server.HTTPServer(("127.0.0.1", PORT), Reply) as server:
        while not got:
            server.handle_request()
    return got


def main():
    client = input("Client ID: ").strip()
    secret = getpass.getpass("Client Secret (stays hidden as you paste): ").strip()
    if not client.isdigit() or not secret:
        return "The Client ID should be a number and the Client Secret can't be empty. Nothing was saved."
    state = secrets.token_urlsafe(16)
    print("Opening Strava. Leave the boxes ticked and press Authorize.")
    webbrowser.open(f"{STRAVA}/oauth/authorize?" + urllib.parse.urlencode({
        "client_id": client, "redirect_uri": f"http://localhost:{PORT}/", "response_type": "code",
        "approval_prompt": "force", "scope": "read,activity:read", "state": state}))
    got = wait_for_code(state)
    if "code" not in got or "activity:read" not in got.get("scope", ""):
        return "Strava didn't give permission to read activities. Nothing was saved; run this again."
    form = urllib.parse.urlencode({"client_id": client, "client_secret": secret,
                                   "code": got["code"], "grant_type": "authorization_code"}).encode()
    try:
        with urllib.request.urlopen(f"{STRAVA}/api/v3/oauth/token", form, timeout=30) as r:
            refresh = json.load(r)["refresh_token"]
    except (OSError, KeyError, ValueError) as e:
        return f"Strava refused the sign-in ({getattr(e, 'code', type(e).__name__)}). Check the Client Secret. Nothing was saved."
    for name, value in (("STRAVA_CLIENT_ID", client), ("STRAVA_CLIENT_SECRET", secret), ("STRAVA_REFRESH_TOKEN", refresh)):
        if subprocess.run(["gh", "secret", "set", name, "--repo", REPO], input=value.encode()).returncode:
            return f"GitHub didn't accept {name}. Run this again."
    print("All three saved. Tell Claude: Strava is connected.")


if __name__ == "__main__":
    sys.exit(main())
