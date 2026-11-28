#!/usr/bin/env python3
"""Claude plan usage (5-hour and weekly limits) as JSON, for the GNOME top bar.

Uses the login Claude Code keeps in ~/.claude/.credentials.json and the same
endpoint as the /usage command. The endpoint is undocumented and may change.
The token is never printed. When the access token has expired it is renewed
with the refresh token, the same way Claude Code does it, and the credentials
file is updated atomically (mode 600) so Claude Code keeps working. If the
renewal fails the file is left untouched and the last known value is returned
with "stale": true.
"""
import fcntl
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request

CREDENTIALS = os.path.expanduser("~/.claude/.credentials.json")
URL = "https://api.anthropic.com/api/oauth/usage"
TOKEN_URL = "https://platform.claude.com/v1/oauth/token"
CLIENT_ID = "9d1c250a-e61b-44d9-88ed-5944d1962f5e"  # Claude Code's public OAuth client
CACHE = os.path.expanduser("~/.cache/claude-usage.json")
LOCK = os.path.expanduser("~/.cache/claude-usage.lock")
MARGIN = 60  # renew this many seconds before the token expires


def from_cache(error):
    try:
        with open(CACHE) as f:
            out = json.load(f)
    except (OSError, ValueError):
        return {"error": error}
    out.update(stale=True, error=error)
    return out


def read_credentials():
    with open(CREDENTIALS) as f:
        data = json.load(f)
    return data, data["claudeAiOauth"]


def expired(oauth):
    return oauth.get("expiresAt", 0) / 1000 < time.time() + MARGIN


def write_credentials(data):
    """Replace the credentials file atomically, keeping its (private) mode."""
    directory = os.path.dirname(CREDENTIALS)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".credentials.")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, CREDENTIALS)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def renew():
    """A usable OAuth block, renewing the token if needed; None if that fails."""
    os.makedirs(os.path.dirname(LOCK), exist_ok=True)
    with open(LOCK, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            # Read again under the lock: Claude Code may have renewed it meanwhile
            data, oauth = read_credentials()
        except (OSError, ValueError, KeyError):
            return None
        if not expired(oauth):
            return oauth
        if not oauth.get("refreshToken"):
            return None
        body = json.dumps({
            "grant_type": "refresh_token",
            "refresh_token": oauth["refreshToken"],
            "client_id": CLIENT_ID,
        }).encode()
        req = urllib.request.Request(TOKEN_URL, data=body, headers={
            "Content-Type": "application/json",
            "User-Agent": "claude-code",
        })
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                new = json.load(r)
            oauth["accessToken"] = new["access_token"]
            oauth["expiresAt"] = int((time.time() + int(new["expires_in"])) * 1000)
            if new.get("refresh_token"):
                oauth["refreshToken"] = new["refresh_token"]
            write_credentials(data)
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
            return None
        return oauth


def fetch():
    try:
        _, oauth = read_credentials()
    except (OSError, ValueError, KeyError):
        return from_cache("Log in to Claude Code (run claude, then /login)")
    if expired(oauth):
        oauth = renew()
        if oauth is None:
            return from_cache("Login expired: run claude in a terminal and use /login")

    req = urllib.request.Request(URL, headers={
        "Authorization": f"Bearer {oauth['accessToken']}",
        "anthropic-beta": "oauth-2025-04-20",
        "User-Agent": "claude-code",
    })
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        return from_cache(f"HTTP error {e.code}")
    except (urllib.error.URLError, TimeoutError, ValueError):
        return from_cache("No connection")

    out = {}
    for key, src in (("session", "five_hour"), ("weekly", "seven_day")):
        block = data.get(src) or {}
        util = block.get("utilization")
        out[key] = None if util is None else round(util)
        out[key + "_resets_at"] = block.get("resets_at")
    out["fetched_at"] = int(time.time())
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w") as f:
            json.dump(out, f)
    except OSError:
        pass
    return out


if __name__ == "__main__":
    json.dump(fetch(), sys.stdout)
    print()
