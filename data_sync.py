"""Keeps the source CSVs in Data/ in step with a `data` branch on GitHub, so
new scores never have to be committed by hand.

Sync is off (and every function here does nothing) until .streamlit/secrets.toml,
or the host's secrets settings, contains:

    [github]
    token = "..."                    # needs read/write access to repo contents
    repo = "sjlarimer/TimeGuessr"
    branch = "data"                  # optional, defaults to "data"

One-time setup, which creates the data branch from your local CSVs:

    python data_sync.py init
"""
import base64
import hashlib
import json
import os
import shutil
import sys
import threading
import time
import urllib.error
import urllib.request

import streamlit as st

# Only raw inputs are synced. Timeguessr_Stats.csv is rebuilt by Score_Update.
FILES = [
    "Data/Timeguessr_Actuals_Parsed.csv",
    "Data/Timeguessr_Averages_Parsed.csv",
    "Data/Timeguessr_Michael_Parsed.csv",
    "Data/Timeguessr_Sarah_Parsed.csv",
]
STATE_PATH = "Data/.sync_state.json"
BACKUP_DIR = "Data/unsynced_backup"
CHECK_EVERY = 30  # seconds between checks for new remote data

lock = threading.RLock()
_last_check = 0.0


class Conflict(Exception):
    """The data branch moved since we last pulled it."""


def _config():
    try:
        cfg = dict(st.secrets["github"])
    except Exception:  # no secrets file, or no [github] section
        return None
    if not cfg.get("token") or not cfg.get("repo"):
        return None
    cfg.setdefault("branch", "data")
    return cfg


def enabled():
    return _config() is not None


def _api(cfg, method, path, body=None):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{cfg['repo']}/{path}",
        data=None if body is None else json.dumps(body).encode(),
        method=method,
        headers={
            "Authorization": f"Bearer {cfg['token']}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "timeguessr-dashboard",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def _blob_sha(content):
    return hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()


def _read(path):
    with open(path, "rb") as f:
        return f.read()


def _load_state():
    try:
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1)


def _head(cfg):
    return _api(cfg, "GET", f"git/ref/heads/{cfg['branch']}")["object"]["sha"]


def _upload(cfg, content):
    return _api(cfg, "POST", "git/blobs", {
        "content": base64.b64encode(content).decode(), "encoding": "base64"})["sha"]


def _push(cfg, message):
    """Commit every changed CSV to the data branch in a single commit."""
    state = _load_state()
    if not state.get("commit"):
        raise RuntimeError("this copy has never synced with the data branch")
    known = state.get("files", {})
    changed = {p: _read(p) for p in FILES if os.path.exists(p)}
    changed = {p: c for p, c in changed.items() if _blob_sha(c) != known.get(p)}
    if changed:
        entries = [{"path": p, "mode": "100644", "type": "blob", "sha": _upload(cfg, c)}
                   for p, c in changed.items()]
        tree = _api(cfg, "POST", "git/trees",
                    {"base_tree": state["tree"], "tree": entries})["sha"]
        commit = _api(cfg, "POST", "git/commits", {
            "message": message, "tree": tree, "parents": [state["commit"]]})["sha"]
        try:
            _api(cfg, "PATCH", f"git/refs/heads/{cfg['branch']}",
                 {"sha": commit, "force": False})
        except urllib.error.HTTPError as e:
            if e.code == 422:  # not a fast-forward: someone else pushed first
                raise Conflict() from e
            raise
        known.update({e["path"]: e["sha"] for e in entries})
        state.update(commit=commit, tree=tree, files=known)
    state["pending"] = False
    _save_state(state)


def _pull(cfg):
    """Download the data branch if it moved. Returns a warning string or None."""
    state = _load_state()
    head = _head(cfg)
    if head == state.get("commit"):
        if state.get("pending"):  # an earlier upload failed; retry it
            _push(cfg, "Upload saved entries")
        return None

    tree = _api(cfg, "GET", f"git/commits/{head}")["tree"]["sha"]
    remote = {e["path"]: e["sha"]
              for e in _api(cfg, "GET", f"git/trees/{tree}?recursive=1")["tree"]
              if e["path"] in FILES}
    stale = [p for p, sha in remote.items()
             if not os.path.exists(p) or _blob_sha(_read(p)) != sha]

    # Back up anything local that could hold entries the branch never received.
    warning = None
    if state.get("pending") or not state.get("commit"):
        doomed = [p for p in stale if os.path.exists(p)]
        if doomed:
            folder = os.path.join(BACKUP_DIR, time.strftime("%Y%m%d-%H%M%S"))
            os.makedirs(folder, exist_ok=True)
            for p in doomed:
                shutil.copy2(p, folder)
            if state.get("pending"):
                warning = (f"Newer data was downloaded over entries that had not been "
                           f"uploaded. Your copies are in {folder}.")

    # Fetch everything before writing, so a dropped connection changes nothing.
    fetched = {p: base64.b64decode(_api(cfg, "GET", f"git/blobs/{remote[p]}")["content"])
               for p in stale}
    for p, content in fetched.items():
        with open(p, "wb") as f:
            f.write(content)
    _save_state({"commit": head, "tree": tree, "files": remote, "pending": False})

    if fetched:
        from Score_Update import score_update
        score_update()
    return warning


def pull(force=False):
    """Bring Data/ up to date. Never raises; returns a warning string or None."""
    global _last_check
    cfg = _config()
    if cfg is None:
        return None
    with lock:
        if not force and time.time() - _last_check < CHECK_EVERY:
            return None
        _last_check = time.time()
        try:
            return _pull(cfg)
        except Exception as e:
            return f"Could not sync with GitHub, so data may be out of date: {e}"


def push(message):
    """Upload after a save. Returns (ok, note). ok=False means the entry was
    discarded because someone else saved first, and must be saved again."""
    cfg = _config()
    if cfg is None:
        return True, ""
    with lock:
        state = _load_state()
        state["pending"] = True
        _save_state(state)
        try:
            _push(cfg, message)
            return True, " (uploaded)"
        except Conflict:
            pull(force=True)
            return False, "Someone else saved at the same time. Press Save again."
        except Exception as e:
            return True, f" (on this computer only, upload will be retried: {e})"


def init():
    """Create the data branch, holding only the source CSVs and no code history."""
    cfg = _config()
    if cfg is None:
        sys.exit("Add a [github] section with token and repo to .streamlit/secrets.toml first.")
    try:
        _head(cfg)
        sys.exit(f"Branch '{cfg['branch']}' already exists; nothing to do.")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    entries = [{"path": p, "mode": "100644", "type": "blob", "sha": _upload(cfg, _read(p))}
               for p in FILES]
    tree = _api(cfg, "POST", "git/trees", {"tree": entries})["sha"]
    commit = _api(cfg, "POST", "git/commits",
                  {"message": "Initial data", "tree": tree, "parents": []})["sha"]
    _api(cfg, "POST", "git/refs", {"ref": f"refs/heads/{cfg['branch']}", "sha": commit})
    _save_state({"commit": commit, "tree": tree,
                 "files": {e["path"]: e["sha"] for e in entries}, "pending": False})
    print(f"Created branch '{cfg['branch']}' in {cfg['repo']}.")


if __name__ == "__main__":
    if sys.argv[1:] != ["init"]:
        sys.exit("Usage: python data_sync.py init")
    init()
