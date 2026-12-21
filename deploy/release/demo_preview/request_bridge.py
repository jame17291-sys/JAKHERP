"""Preview only. Bounded frames on private SSH stdio, no remote listener or request replay."""
import inspect, ipaddress, json, queue, re, shlex, subprocess, threading, time

LIMIT = 32 * 1024**2
META = 65536

def origin(address, port, expiry):
    import sys, time, json, signal, http.client, ipaddress, re
    ip = ipaddress.IPv4Address(address)
    if not ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_unspecified or ip.is_multicast:
        raise ValueError("invalid candidate address")
    if port not in (8069,18069) or not 0 < expiry-time.time() <= 1800:
        raise ValueError("invalid target or expiry")
    signal.setitimer(signal.ITIMER_REAL, expiry-time.time())
    source, sink = sys.stdin.buffer, sys.stdout.buffer
    sink.write(b"READY\n")
    sink.flush()
    while True:
        line=source.readline(META+1)
        if not line: return
        if len(line)>META or not line.endswith(b"\n"): raise ValueError("invalid frame")
        method,path,headers,size=json.loads(line)
        if (method not in ("GET","HEAD","POST") or not isinstance(path,str)
            or not path.startswith("/") or path.startswith("//") or re.search(r"[\x00-\x20\x7f]",path)
            or not isinstance(headers,dict) or type(size)!=int or not 0<=size<=LIMIT):
            raise ValueError("bad request")
        allowed={"accept","accept-language","content-type","cookie","range","x-requested-with"}
        if any(k.lower() not in allowed or not isinstance(v,str) or "\r" in v or "\n" in v for k,v in headers.items()):
            raise ValueError("bad fields")
        body=source.read(size)
        if len(body)!=size or time.time()>=expiry: raise ValueError("incomplete or expired")
        # No origin socket exists until both headers and body have crossed SSH.
        headers.update({"Host":"127.0.0.1:18069","Accept-Encoding":"identity","Connection":"close"})
        c=http.client.HTTPConnection(address,port,timeout=40)
        try:
            c.request(method,path,body or None,headers)
            r=c.getresponse()
            data=r.read(LIMIT+1)
            n=r.getheader("Content-Length")
            if len(data)>LIMIT or (method!="HEAD" and r.status not in (204,304) and n is not None and n!=str(len(data))):
                raise ValueError("invalid origin length")
            meta=json.dumps([r.status,r.getheaders(),len(data)]).encode()+b"\n"
            if len(meta)>META: raise ValueError("large origin headers")
        finally:
            c.close()
        sink.write(meta)
        sink.write(data)
        sink.flush()

def command(ready,expiry):
    code=f"LIMIT={LIMIT}\nMETA={META}\n"+inspect.getsource(origin)+"\nimport sys\norigin(sys.argv[1],int(sys.argv[2]),float(sys.argv[3]))"
    return shlex.join(["python3","-IBc",code,str(ipaddress.IPv4Address(ready["address"])),
                       str(int(ready["remote_port"])),str(float(expiry))])

class Bridge:
    def __init__(self,client,vm,ready,expiry):
        self.argv=[*client,"-T",vm,command(ready,expiry)]
        self.expiry=expiry
        self.pool=queue.Queue()
        self.closed=threading.Event()
        self.all=[]
    def __enter__(self):
        try:
            for _ in range(4):
                p=subprocess.Popen(self.argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
                self.all.append(p)
            for p in self.all:
                timer=threading.Timer(15,p.kill)
                timer.start()
                try:
                    if p.stdout.readline(16)!=b"READY\n": raise OSError("private bridge unavailable")
                finally: timer.cancel()
                self.pool.put(p)
            return self
        except BaseException:
            self.close()
            raise
    def __exit__(self,*args):
        self.close()
    def close(self):
        self.closed.set()
        for p in self.all:
            try: p.stdin.close()
            except OSError: pass
            try: p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(timeout=3)
            p.stdout.close()
    def request(self,path,method="GET",headers=None,body=None,*,delay=0):
        data=body or b""
        frame=json.dumps([method,path,headers or {},len(data)]).encode()+b"\n"
        if len(frame)>META or len(data)>LIMIT: raise ValueError("large request")
        if self.closed.is_set() or time.time()>=self.expiry: raise OSError("preview closed")
        try: p=self.pool.get(timeout=35)
        except queue.Empty: raise OSError("preview capacity exhausted") from None
        timer=threading.Timer(48,p.kill)
        timer.start()
        try:
            if self.closed.is_set() or time.time()>=self.expiry or p.poll() is not None:
                raise OSError("channel unavailable")
            if delay: # isolated fault injection only, never supplied by HTTP clients
                p.stdin.write(frame[:1])
                p.stdin.flush()
                time.sleep(delay)
                frame=frame[1:]
            p.stdin.write(frame)
            p.stdin.write(data)
            p.stdin.flush()
            line=p.stdout.readline(META+1)
            if len(line)>META or not line.endswith(b"\n"): raise OSError("bad response frame")
            status,fields,size=json.loads(line)
            if type(size)!=int or not 0<=size<=LIMIT: raise OSError("bad response length")
            result=p.stdout.read(size)
            if len(result)!=size: raise OSError("short response")
            return status,fields,result
        except BaseException:
            self.closed.set() # Unknown outcome. Never retry a request.
            raise
        finally:
            timer.cancel()
            self.pool.put(p)
