"""The one HTTP client: bounded per host, cached on disk, polite, with a hard deadline."""
import hashlib
import json
import re
import socket
import ssl
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from . import config
from .util import now_iso


class Limiter:
    """At most `limit` requests in flight per host, and `rps` per second for one host."""

    def __init__(self, per_host=4):
        self.per_host = per_host
        self._sem = {}
        self._lock = threading.Lock()
        self._next = {}

    def _sems(self, host):
        with self._lock:
            return self._sem.setdefault(host, threading.Semaphore(self.per_host))

    def wait_turn(self, host, rps=None):
        if not rps:
            return
        with self._lock:
            due = self._next.get(host, 0.0)
            self._next[host] = max(time.time(), due) + 1.0 / rps
        delay = due - time.time()
        if delay > 0:
            time.sleep(delay)

    def acquire(self, host):
        return self._sems(host)


class Cache:
    def __init__(self, root, enabled=True):
        self.root = Path(root).expanduser()
        self.enabled = enabled
        try:
            self.root.mkdir(parents=True, exist_ok=True)
        except OSError:
            self.enabled = False
        self._lock = threading.Lock()

    def _path(self, key):
        digest = re.sub(r"[^A-Za-z0-9_.-]", "_", key)[:150]
        return self.root / (hashlib.sha256(key.encode()).hexdigest()[:20] + "-" + digest)

    def get(self, key):
        if not self.enabled:
            return None
        p = self._path(key)
        try:
            raw = json.loads(p.read_text())
            age = datetime.now(timezone.utc) - datetime.fromisoformat(raw["at"])
            if age > config.CACHE_TTL:
                return None
            return raw["value"]
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def put(self, key, value):
        if not self.enabled:
            return
        p = self._path(key)
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", dir=self.root,
                    prefix=p.name + ".", suffix=".tmp", delete=False) as handle:
                tmp = Path(handle.name)
                json.dump({"at": now_iso(), "value": value}, handle)
            with self._lock:
                tmp.replace(p)
        except OSError:
            pass
        finally:
            if tmp is not None:
                try:
                    tmp.unlink()
                except OSError:
                    pass


def _with_deadline(fn, seconds):
    """Run fn() under a hard wall-clock cap.

    urllib's timeout covers connect() but a host that accepts the connection and then
    trickles, or a connect that hangs mid-handshake, can hold a worker far longer than
    the timeout. The cap is the deadline for the whole request.
    """
    result = {}
    error = {}

    def runner():
        try:
            result["value"] = fn()
        except BaseException as e:  # noqa: BLE001 - reported, never swallowed
            error["value"] = e

    t = threading.Thread(target=runner, daemon=True)
    t.start()
    t.join(seconds)
    if t.is_alive():
        raise socket.timeout("deadline %.0fs exceeded" % seconds)
    if "value" in error:
        raise error["value"]
    return result.get("value")


class Http:
    """One HTTP client: bounded, cached, polite."""

    def __init__(self, cache, per_host=4, timeout=20):
        self.cache = cache
        self.limiter = Limiter(per_host)
        self.timeout = timeout
        self.ctx = ssl.create_default_context()

    def fetch(self, url, data=None, headers=None, method=None, timeout=None,
              rps=None, no_cache=False):
        key = f"{method or ('POST' if data else 'GET')} {url} {(data or b'')[:200]!r}"
        if not no_cache:
            hit = self.cache.get(key)
            if hit is not None:
                return hit
        host = urllib.parse.urlsplit(url).hostname or ""
        out = None
        with self.limiter.acquire(host):
            for attempt in (0, 1):
                self.limiter.wait_turn(host, rps)
                out = self._once(url, data, headers, method, timeout)
                # Retry once on a timeout or a 429, but never on a slow host: a page that
                # trickled past its deadline costs the same again.
                if (out["http"] == 429 or (out["http"] == 0 and not out.get("slow"))) \
                        and attempt == 0:
                    time.sleep(1.5)
                    continue
                break
        # Cache every answer that is an answer, including "cannot reach it" and a 404, so a
        # second run costs no network for them. A 202 is a refusal, not an answer.
        # A 403 to a query we posted (the trademark register) is a refusal too: never keep it.
        if out["http"] in (200, 404) or (out["http"] == 403 and not data) \
                or (out["http"] == 0 and out.get("error")):
            self.cache.put(key, out)
        return out

    def _once(self, url, data, headers, method, timeout):
        h = {"User-Agent": config.UA_TOOL,
             "Accept": "text/html,application/json;q=0.9,*/*;q=0.8"}
        if headers:
            h.update(headers)
        if isinstance(data, str):
            data = data.encode()
        req = urllib.request.Request(url, data=data, headers=h, method=method)
        res = {"url": url, "http": 0, "body": "", "final_url": url, "error": None,
               "tls_error": None, "slow": False}
        ctx = self.ctx
        limit = timeout or self.timeout
        try:
            return _with_deadline(
                lambda: self._request(req, ctx, res, limit), limit + 2)
        except socket.timeout:
            res["slow"] = True
            res["error"] = "timeout"
        except ssl.SSLError as e:
            res["tls_error"] = str(e)[:160]
            res["error"] = "tls"
        except urllib.error.HTTPError as e:
            res["http"] = e.code
            try:
                res["body"] = (e.read(config.MAX_BODY) or b"").decode("utf-8", "replace")
            except Exception:
                res["body"] = ""
        except Exception as e:
            res["error"] = str(e)[:160]
        return res

    def _request(self, req, ctx, res, limit):
        deadline = time.time() + limit
        with urllib.request.urlopen(req, timeout=limit, context=ctx) as r:
            scheme = urllib.parse.urlsplit(r.geturl()).scheme
            if scheme not in ("http", "https"):
                res["error"] = "refused non-http redirect: " + r.geturl()
                return res
            res["http"] = r.status
            res["final_url"] = r.geturl()
            chunks, size = [], 0
            while size < config.MAX_BODY:
                if time.time() > deadline:
                    res["slow"] = True
                    break
                chunk = r.read(min(65536, config.MAX_BODY - size))
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
            res["body"] = b"".join(chunks).decode("utf-8", "replace")
        return res
