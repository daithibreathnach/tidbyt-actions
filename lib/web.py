"""
Web requests that try again before giving up.

urlopen() is a drop-in for urllib.request.urlopen: outside services are often
busy (HTTP 429) or slow for a few seconds, and one blip should not fail a run.
The whole reply is read inside the retry, so a stall part-way is covered too.
Home Assistant calls do not use this: a house being offline is not a blip.
"""
import http.client
import io
import time
import urllib.error
import urllib.request

WAITS = (3, 8)        # seconds to pause before the 2nd and 3rd try
BUDGET = 25           # no new try after this long, so a dead service can't stall a run
RETRY_CODES = {408, 425, 429, 500, 502, 503, 504}


class Response(io.BytesIO):
    """The full reply body, plus the HTTP status."""
    def __init__(self, body, status):
        super().__init__(body)
        self.status = status


def urlopen(req, timeout=15):
    start = time.monotonic()
    for wait in (*WAITS, None):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return Response(r.read(), r.status)
        except (OSError, http.client.HTTPException) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code not in RETRY_CODES:
                raise          # a real refusal (bad token, not found): retrying won't help
            if wait is None or time.monotonic() - start > BUDGET:
                raise
            print(f"  request failed ({e}) - trying again in {wait}s", flush=True)
            time.sleep(wait)
