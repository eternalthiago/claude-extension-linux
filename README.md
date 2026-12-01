# Claude Usage for GNOME

GNOME Shell extension that shows how much of your Claude plan you have used in the top bar: the 5-hour limit and the weekly limit (`5h 12% · 7d 40%`).

- Each value turns orange from 80% and red from 90%, with a notification when a chosen level is crossed (once per limit period).
- The menu shows when each limit resets.
- Alerts are optional and configurable from the menu: **Usage alerts** turns them on or off, and **Alert at** chooses the levels (50, 70, 80, 90 and 95%; 80 and 90 by default). The choice is saved in `~/.config/claude-usage.json`.
- Refreshes every 5 minutes. With no connection or an expired login, it shows the last known value dimmed.

## How it works

The `claude_usage.py` script (installed as `claude-usage`) reads the login the Claude app / Claude Code keeps in `~/.claude/.credentials.json` and queries the same endpoint used by the `/usage` command. The script never prints the token. When the access token expires (they last about 8 hours) it renews it with the refresh token, the same way Claude Code does, and updates the credentials file atomically (mode 600) under a lock, so Claude Code keeps working. If the renewal fails, the file is left untouched and the last known value is shown dimmed; run `claude` and use `/login` to sign in again.

> The endpoint is undocumented and may change without notice.

## Install

```bash
./build-deb.sh            # builds dist/gnome-claude-usage_1.0.0_all.deb
sudo apt install ./dist/gnome-claude-usage_1.0.0_all.deb
gnome-extensions enable claude-usage@local
```

Restart GNOME Shell (X11: Alt+F2, `r`, Enter; Wayland: log out and back in).

For another version: `./build-deb.sh 1.1.0`.

## Requirements

- GNOME Shell 45 to 49
- Python 3
- Logged in to Claude Code (`claude`, then `/login`), which creates `~/.claude/.credentials.json`
