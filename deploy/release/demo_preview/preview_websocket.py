"""Cloud Shell preview only. One authenticated SSH stream per WebSocket to the same private candidate."""
import base64, hashlib, ipaddress, re, select, socket, subprocess, threading, time
from urllib.parse import urlsplit

def configure(server,client,vm,ready,expires):
    ip=ipaddress.IPv4Address(ready["address"])
    if not ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_unspecified or ip.is_multicast:
        raise ValueError("refused websocket destination")
    port=server.server_port
    url=subprocess.check_output(["cloudshell","get-web-preview-url","-p",str(port)],timeout=12,text=True).strip().rstrip('/')
    if not re.fullmatch(r"https://"+str(port)+r"-[a-z0-9.-]+\.cloudshell\.dev",url):
        raise ValueError("unexpected private preview URL")
    server.ws_config=([*client,"-T","-W",str(ip)+":8072",vm],url,expires,threading.BoundedSemaphore(3))

def handshake(handler,expected):
    h=handler.headers
    if (handler.command!="GET" or urlsplit(handler.path).path!="/websocket"
        or not re.fullmatch(r'/websocket(?:\?[a-zA-Z0-9%._=&+-]{1,256})?',handler.path)
        or h.get_all("Origin")!=[expected] or h.get("Upgrade","").lower()!="websocket"
        or "upgrade" not in {v.lower().strip() for v in h.get("Connection","").split(",")}
        or h.get_all("Sec-WebSocket-Version")!=["13"] or h.get_all("Transfer-Encoding")
        or h.get_all("Content-Length",["0"])!=["0"] or len(h.get_all("Sec-WebSocket-Key",[]))!=1):
        raise ValueError("invalid upgrade")
    key=h["Sec-WebSocket-Key"]
    if len(base64.b64decode(key,validate=True))!=16: raise ValueError("bad key")
    accept=base64.b64encode(hashlib.sha1((key+"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
    cookie=h.get("Cookie","")
    if "\r" in cookie or "\n" in cookie or len(cookie)>16384:raise ValueError("unsafe cookie")
    request=("GET "+handler.path+" HTTP/1.1\r\nHost: 127.0.0.1:18069\r\nOrigin: "+expected+
        "\r\nConnection: Upgrade\r\nUpgrade: websocket\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: "+key+
        ("\r\nCookie: "+cookie if cookie else "")+"\r\n\r\n").encode('latin1')
    return request,accept

def serve(handler,audit):
    handler.close_connection=True
    cmd,expected,expiry,slots=handler.server.ws_config
    try: data,accept=handshake(handler,expected)
    except ValueError:
        audit("websocket_refused",same_origin=handler.headers.get("Origin")==expected,
              upgrade=handler.headers.get("Upgrade","").lower()=="websocket")
        handler.reply(403,[],b"Invalid preview upgrade")
        return
    if time.time()>=expiry or not slots.acquire(False):
        handler.reply(503,[],b"Websocket unavailable")
        return
    try:
        with context_socket(cmd) as peer:
            peer.settimeout(10)
            peer.sendall(data)
            with peer.makefile('rb',buffering=0) as stream:
                line=stream.readline(256)
                if not re.match(rb"HTTP/1\.[01] 101 ",line):
                    audit("websocket_handshake_failed")
                    raise OSError("no upgrade")
                headers={}
                for _ in range(50):
                    line=stream.readline(4096)
                    if line==b"\r\n": break
                    name,value=line.decode('latin1').split(':',1)
                    headers[name.lower()]=value.strip()
                else: raise OSError("upgrade response too large")
                if (headers.get('sec-websocket-accept')!=accept or headers.get('upgrade','').lower()!='websocket'
                    or 'upgrade' not in headers.get('connection','').lower()):
                    raise OSError("bad upgrade")
            handler.send_response(101)
            for name,value in [('Upgrade','websocket'),('Connection','Upgrade'),('Sec-WebSocket-Accept',accept)]:
                handler.send_header(name,value)
            handler.end_headers()
            audit("websocket_upgraded",status=101)
            try:
                client=handler.connection
                while time.time()<expiry and not handler.server.bridge.closed.is_set():
                    for src in select.select([client,peer],[],[],1)[0]:
                        block=src.recv(65536)
                        if not block: return
                        (peer if src is client else client).sendall(block)
            except OSError: return
    finally:
        slots.release()

from contextlib import contextmanager
@contextmanager
def context_socket(cmd):
    a,b=socket.socketpair()
    with a,b:
        p=subprocess.Popen(cmd,stdin=b,stdout=b,stderr=subprocess.DEVNULL)
        b.close()
        try: yield a
        finally:
            a.close()
            try:p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(timeout=3)
