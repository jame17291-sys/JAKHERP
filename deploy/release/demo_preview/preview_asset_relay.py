#!/usr/bin/env python3
"""Loopback-only Cloud Shell preview relay for one demo release's verified script bundle.

From the 18 December 2026 c7d6f177 release. The Cloud Shell web preview could not deliver the
large script bundle whole (HTTP 408 and truncated responses); the relay reads it from the private
candidate in verified ranges over SSH, checks its size and SHA-256, and serves it compressed.
The bundle's path, size and SHA-256 now come from the run's private-ready receipt (pin()).
"""
import preview_websocket, framing
import gzip
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import secrets
import threading
import json
import re
import time
from urllib.parse import urlsplit

ASSET = None
SHA = None
SIZE = None


def pin(asset, sha256, size):
    """The script this preview must deliver whole: from the candidate's private-ready receipt."""
    global ASSET, SHA, SIZE
    if (not isinstance(asset, str) or not re.fullmatch(r"/web/assets/[a-f0-9]{7}/web[.]assets_web[.]min[.]js", asset)
            or not isinstance(sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", sha256)
            or type(size) is not int or not 0 < size <= LIMIT):
        raise ValueError("invalid script pin")
    ASSET, SHA, SIZE = asset, sha256, size
LIMIT = 32 * 1024**2
FORWARD = {"accept", "accept-language", "content-type", "cookie", "range", "x-requested-with"}
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
       "te", "trailer", "transfer-encoding", "upgrade", "content-length", "server", "date"}

# Only the immutable, pinned script is retried. Never replay a user's request.
PART = 1024 * 1024
TRIES = 3

class InvalidAsset(ValueError):
    pass


def audit(event, **values):
    # No URLs, query strings, request headers, cookies, response bodies or credentials.
    print(json.dumps(dict(event=event, **values), sort_keys=True), flush=True)


def read_part(port, start, end, deadline):
    expected = end - start + 1
    for attempt in range(1, TRIES+1):
        left = deadline - time.monotonic()
        if left <= 0:
            raise InvalidAsset("deadline")
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=min(20, left))
        status, declared, data = None, None, bytearray()
        try:
            conn.request("GET", ASSET, headers={
                "Host": "127.0.0.1:18069", "Accept-Encoding": "identity",
                "Connection": "close", "Range": f"bytes={start}-{end}"})
            r = conn.getresponse()
            status = r.status
            value = r.getheader("Content-Length", "")
            declared = int(value) if value.isdecimal() and len(value) <= 10 else None
            if (status != 206 or value != str(expected)
                    or r.getheader("Content-Range") != f"bytes {start}-{end}/{SIZE}"
                    or r.getheader("Content-Encoding", "identity").lower() != "identity"
                    or r.getheader("Transfer-Encoding") is not None
                    or r.getheader("Content-Type", "").split(";")[0].lower()
                    not in ("application/javascript", "text/javascript")):
                audit("invalid_headers", start=start, status=status, declared=declared)
                raise InvalidAsset("metadata")
            while len(data) < expected:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise InvalidAsset("deadline")
                chunk = r.read1(min(65536, expected-len(data)))
                if not chunk:
                    break
                data.extend(chunk)
            if len(data) == expected:
                return bytes(data)
            reason = "short_read"
        except (OSError, http.client.IncompleteRead, http.client.RemoteDisconnected) as error:
            reason = type(error).__name__
        finally:
            conn.close()
        audit("interrupted", reason=reason, start=start, attempt=attempt, status=status,
              declared=declared, received=len(data), sha256=hashlib.sha256(data).hexdigest())
        if attempt < TRIES:
            time.sleep(0.15 * attempt)
    raise InvalidAsset("interrupted")


def fetch_bundle(port):
    started = time.monotonic()
    deadline = started + 100
    raw = b"".join(read_part(port, a, min(a+PART, SIZE)-1, deadline)
                   for a in range(0, SIZE, PART))
    digest = hashlib.sha256(raw).hexdigest()
    if len(raw) != SIZE or digest != SHA or time.monotonic() >= deadline:
        audit("rejected", received=len(raw), sha256=digest)
        raise InvalidAsset("content or deadline")
    compressed = gzip.compress(raw, compresslevel=4, mtime=0)
    if gzip.decompress(compressed) != raw:
        raise InvalidAsset("gzip")
    audit("verified", received=len(raw), sha256=digest, gzip_bytes=len(compressed),
          elapsed_ms=round((time.monotonic()-started)*1000))
    return compressed, hashlib.sha256(compressed).digest()


class Bundle:
    """One preview, one candidate, one in-memory verified representation."""
    def __init__(self, port):
        self.port = port
        self.lock = threading.Lock()
        self.value = None
        self.failed = False

    def get(self):
        with self.lock:
            if self.failed:
                raise InvalidAsset("earlier integrity failure")
            try:
                if self.value is None:
                    self.value = fetch_bundle(self.port)
                body, pinned = self.value
                if hashlib.sha256(body).digest() != pinned:
                    raise InvalidAsset("memory representation")
                return body
            except Exception:
                self.failed = True
                raise


class Proxy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        # Do not log credentials, paths, or ERP requests.
        pass

    def upstream(self, path, method="GET", headers=None, body=None):
        return self.server.bridge.request(path,method,headers,body)

    def reply(self, status, headers, body):
        self.responding=True
        self.send_response(status)
        for key, value in headers:
            if key.lower() not in HOP:
                self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self.close_connection = True

    def checked_asset(self):
        try:
            body = self.server.bundle.get()
        except (ValueError, OSError, http.client.HTTPException) as exc:
            audit("blocked", kind=type(exc).__name__)
            self.reply(502, [("Content-Type", "text/plain"), ("Cache-Control", "no-store")],
                       b"Origin asset integrity failed")
            return
        self.reply(200, [("Content-Type", "application/javascript"),
                         ("Cache-Control", "private, no-store"),
                         ("Vary", "Accept-Encoding"), ("Content-Encoding", "gzip"),
                         ("X-JAKH-Upstream", f"{SIZE} bytes {SHA}")], body)

    def relay(self):
        parsed = urlsplit(self.path)
        path = parsed.path
        if not self.path.startswith("/") or parsed.netloc or parsed.scheme:
            self.reply(400, [], b"Invalid path")
            return
        if path=="/websocket" and hasattr(self.server,"ws_config"):
            preview_websocket.serve(self,audit)
            return
        if path == ASSET:
            self.checked_asset()
        else:
            try:
                self.connection.settimeout(40)
                payload=framing.receive(self.headers,self.rfile,LIMIT)
                if self.headers.get_all("Transfer-Encoding"):
                    audit("chunked_received",size=len(payload),method=self.command)
            except OverflowError:
                self.reply(413,[],b"Request exceeds test capacity")
                return
            except ValueError as e:
                audit("framing_rejected",reason=str(e))
                self.reply(400,[],b"Invalid request framing")
                return
            headers = {k:v for k,v in self.headers.items() if k.lower() in FORWARD}
            status, upstream_headers, body = self.upstream(self.path, self.command, headers, payload)
            if any(k.lower()=="content-type" and v.startswith("text/html")
                             for k,v in upstream_headers):
                # Preview-only revision separates the repaired representation from old browser cache entries.
                old = ASSET.encode()+b'"'
                amended = body.replace(old, ASSET.encode()+b'?preview_gzip='+self.server.nonce.encode()+b'"')
                if amended != body:
                    upstream_headers = [(k,v) for k,v in upstream_headers if k.lower() not in
                                        {"etag","last-modified","cache-control","content-md5","digest"}]
                    upstream_headers.append(("Cache-Control","private, no-store"))
                    body=amended
            self.reply(status, upstream_headers, body)

    def do_GET(self):
        try:
            self.relay()
        except (ValueError, OSError, http.client.HTTPException) as exc:
            self.close_connection=True
            if getattr(self,'responding',False):
                audit('downstream_closed',kind=type(exc).__name__)
                return
            audit('request_failed',kind=type(exc).__name__,socket=self.path.partition('?')[0]=='/websocket')
            try:
                self.reply(502,[("Content-Type","text/plain")],b"Isolated upstream response failed")
            except OSError:
                pass

    do_HEAD = do_GET
    do_POST = do_GET


def make_server(preview_port=18069, upstream_port=18169):
    service = ThreadingHTTPServer(("127.0.0.1", preview_port), Proxy)
    service.upstream_port = upstream_port
    service.bundle = Bundle(upstream_port)
    service.nonce = secrets.token_hex(12)
    return service


