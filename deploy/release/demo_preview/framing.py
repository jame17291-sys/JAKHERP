"""Read a single bounded request. Never forward hop-by-hop framing."""
import re
def receive(headers,stream,limit):
    enc=headers.get_all('Transfer-Encoding',[])
    lengths=headers.get_all('Content-Length',[])
    if len(lengths)>1 or (enc and lengths):raise ValueError("conflicting lengths")
    if not enc:
        field=lengths[0].strip() if lengths else '0'
        if not re.fullmatch(r'[0-9]{1,12}',field):raise ValueError("bad length")
        size=int(field)
        if size>limit:raise OverflowError()
        body=stream.read(size) if size else b''
        if len(body)!=size:raise ValueError("short read")
        return body
    if len(enc)!=1 or enc[0].strip().lower()!='chunked':raise ValueError("unsupported coding")
    buf=bytearray()
    for _ in range(16384):
        line=stream.readline(96)
        if not re.fullmatch(rb'[a-fA-F0-9]{1,16}\r\n',line):raise ValueError("bad chunk")
        size=int(line,16)
        if size>limit-len(buf):raise OverflowError()
        data=stream.read(size) if size else b''
        if len(data)!=size or stream.read(2)!=b'\r\n':raise ValueError("truncated or unexpected trailer")
        if not size:return bytes(buf)
        buf.extend(data)
    raise ValueError("too many chunks")
