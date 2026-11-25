"""Handles and packages: GitHub (through `gh api` when installed), npm, PyPI, crates, App Store."""
import json
import os
import subprocess
import urllib.parse
from pathlib import Path

GITHUB_API = "https://api.github.com/users/"


def github_lookup(name, http):
    if _gh_available():
        out = _gh_api(name)
        if out is not None:
            return out
    res = http.fetch(GITHUB_API + urllib.parse.quote(name), timeout=20,
                     headers={"Accept": "application/vnd.github+json"})
    return _github_from(res)


def _gh_available():
    for d in os.environ.get("PATH", "").split(os.pathsep):
        p = Path(d) / "gh"
        if p.is_file() and os.access(p, os.X_OK):
            return True
    return False


def _gh_api(name):
    """gh api users/NAME with an argument list: no shell, no rate limit by IP."""
    try:
        r = subprocess.run(["gh", "api", "users/" + name], capture_output=True,
                           text=True, timeout=25)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode == 0:
        try:
            return _github_from({"http": 200, "body": r.stdout})
        except ValueError:
            return None
    if "HTTP 404" in (r.stderr or ""):
        return {"exists": False, "http": 404, "via": "gh"}
    if "HTTP 403" in (r.stderr or ""):
        return {"http": 403, "unverified": True, "via": "gh",
                "error": "gh 403"}
    return None


def _github_from(res):
    http_status = res.get("http")
    out = {"http": http_status, "via": res.get("via", "api")}
    if http_status == 200:
        try:
            j = json.loads(res["body"])
        except ValueError:
            out["unverified"] = True
            return out
        out.update({"exists": True, "login": j.get("login"), "type": j.get("type"),
                    "name": j.get("name"), "bio": (j.get("bio") or "")[:160],
                    "url": j.get("html_url"), "created": j.get("created_at"),
                    "public_repos": j.get("public_repos")})
        return out
    if http_status == 404:
        out["exists"] = False
    else:
        out["unverified"] = True
        out["error"] = "http %s" % http_status
    return out


def package_lookup(kind, name, http):
    if kind == "npm":
        url = "https://registry.npmjs.org/" + urllib.parse.quote(name)
    elif kind == "pypi":
        url = "https://pypi.org/pypi/" + urllib.parse.quote(name) + "/json"
    else:
        url = "https://crates.io/api/v1/crates/" + urllib.parse.quote(name)
    res = http.fetch(url, timeout=20, headers={"Accept": "application/json"})
    out = {"kind": kind, "http": res["http"], "url": url}
    if res["http"] == 200:
        out["exists"] = True
        try:
            j = json.loads(res["body"])
            out["title"] = (j.get("name") or (j.get("crate") or {}).get("name")
                            or (j.get("info") or {}).get("name"))
            desc = j.get("description") or (j.get("crate") or {}).get("description") or \
                (j.get("info") or {}).get("summary")
            out["description"] = (desc or "")[:160]
        except ValueError:
            pass
    elif res["http"] == 404:
        out["exists"] = False
    else:
        out["unverified"] = True
    return out


def itunes_lookup(name, http):
    q = urllib.parse.quote(name)
    res = http.fetch("https://itunes.apple.com/search?term=%s&entity=software&limit=15" % q,
                     timeout=20, headers={"Accept": "application/json"})
    out = {"http": res["http"], "hits": []}
    if res["http"] != 200:
        out["unverified"] = True
        return out
    try:
        j = json.loads(res["body"])
    except ValueError:
        out["unverified"] = True
        return out
    low = name.lower()
    for r in j.get("results", []):
        track = (r.get("trackName") or "")
        t = track.lower()
        exact = t == low or t.startswith(low + " ") or t.startswith(low + "-") or \
            t.startswith(low + ":")
        if exact:
            out["hits"].append({"trackName": track,
                                "seller": r.get("sellerName") or r.get("artistName"),
                                "url": r.get("trackViewUrl")})
    return out
