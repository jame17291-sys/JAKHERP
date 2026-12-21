"""Verify local byte ranges at the private origin, compress before SSH, reverify in Cloud Shell."""
import gzip
import hashlib
import inspect
import ipaddress
import json
import shlex
import subprocess
import time
import zlib

import preview_asset_relay as relay


def origin_code():
    # Reuse the same tested range reader on the VM. No remote installation or listener.
    parts = inspect.getsource(relay.read_part).replace('"127.0.0.1", port','address, port')
    if 'address, port' not in parts:
        raise RuntimeError('unrecognized range reader')
    return f"""import sys, http.client, hashlib, json, time, gzip, ipaddress
address, port = sys.argv[1], int(sys.argv[2])
ip = ipaddress.IPv4Address(address)
assert ip.is_private and not (ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_unspecified or ip.is_reserved)
assert port in (8069,18069)
ASSET, SHA, SIZE, PART, TRIES = {repr((relay.ASSET,relay.SHA,relay.SIZE,relay.PART,relay.TRIES))}
class InvalidAsset(ValueError): pass
def audit(event, **values):
    print(json.dumps(dict(event=event, **values)),file=sys.stderr,flush=True)
{parts}
{inspect.getsource(relay.fetch_bundle)}
body, _ = fetch_bundle(port)
sys.stdout.buffer.write(body)
"""


def decode(body):
    if not body or len(body) > relay.SIZE:
        raise relay.InvalidAsset("compressed length")
    decoder = zlib.decompressobj(31)
    try:
        raw = decoder.decompress(body, relay.SIZE + 1)
    except zlib.error as exc:
        raise relay.InvalidAsset("invalid gzip") from exc
    if not decoder.eof and len(raw) <= relay.SIZE:
        raise EOFError("interrupted stream")
    if (decoder.unused_data or decoder.unconsumed_tail or len(raw) != relay.SIZE
            or hashlib.sha256(raw).hexdigest() != relay.SHA):
        raise relay.InvalidAsset("decoded bytes or hash")
    return body, hashlib.sha256(body).digest()


def confirmed_endpoint(read_endpoint):
    # Only retry a lost read, never a failed identity check or a changed candidate.
    for attempt in (1, 2):
        try:
            return read_endpoint()
        except subprocess.TimeoutExpired as exc:
            relay.audit("endpoint_timeout", attempt=attempt)
            if attempt == 2:
                raise relay.InvalidAsset("candidate check unavailable") from exc


def acquire(client, vm, ready, read_endpoint):
    address = ipaddress.IPv4Address(ready["address"])
    if not address.is_private or address.is_loopback or address.is_link_local or address.is_reserved:
        raise ValueError("private candidate required")
    cmd = shlex.join(["python3","-IBc",origin_code(),str(address),str(ready["remote_port"])])
    started = time.monotonic()
    for attempt in (1, 2):
        if confirmed_endpoint(read_endpoint)!=ready:
            raise relay.InvalidAsset("candidate changed")
        try:
            proc = subprocess.run([*client,"-T",vm,cmd],stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE,timeout=45)
            for line in proc.stderr.splitlines():
                if line.startswith(b'{"event":'):
                    event=json.loads(line)
                    relay.audit("origin_"+event["event"], **{k:event[k] for k in
                        ("received","sha256","elapsed_ms","start","declared","reason","attempt","status")
                        if k in event})
            if proc.returncode==255:
                raise EOFError("transport exit")
            if proc.returncode:
                raise relay.InvalidAsset("origin rejected transfer")
            value = decode(proc.stdout)
        except (EOFError,subprocess.TimeoutExpired) as e:
            relay.audit("ssh_interruption",kind=type(e).__name__,attempt=attempt)
            if attempt==2:
                raise relay.InvalidAsset("transfer incomplete") from e
            continue
        if confirmed_endpoint(read_endpoint)!=ready:
            raise relay.InvalidAsset("candidate changed during transfer")
        relay.audit("verified_after_ssh", gzip_bytes=len(value[0]), received=relay.SIZE,
                    sha256=relay.SHA, elapsed_ms=round(1000*(time.monotonic()-started)))
        return value
