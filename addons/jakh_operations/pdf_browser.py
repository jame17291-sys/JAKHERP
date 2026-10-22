"""Sandboxed headless Chromium rendering for governed JAKH reports; no Odoo dependency.

Used by the ERP (local mode, development and CI) and by the separate PDF
service (pdf_service.py), so both render exactly the same way: an offline
browser with its sandbox on, one overall time budget, and the documents
injected with Page.setDocumentContent. The caller validates and merges the
returned PDFs.
"""
import base64
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import time

from lxml import etree, html as lxml_html

try:
    from .browser_launch import BROWSER_PREEXEC, browser_arguments
except ImportError:  # run as the standalone PDF service
    from browser_launch import BROWSER_PREEXEC, browser_arguments

MAX_HTML = 16 * 1024 * 1024
MAX_PDF = 50 * 1024 * 1024
MAX_DOCUMENTS = 20
TIMEOUT_SECONDS = 45
CLASS = "contains(concat(' ', normalize-space(@class), ' '), ' %s ')"


def render_parts(documents, binary):
    """Render each self-contained HTML document to a PDF; returns the raw PDFs in order."""
    if not binary:
        raise ValueError('missing-chromium')
    if not documents or len(documents) > MAX_DOCUMENTS or any(len(document) > MAX_HTML for document in documents):
        raise ValueError('invalid-documents')
    import websocket
    parts = []
    deadline = time.monotonic() + TIMEOUT_SECONDS
    with tempfile.TemporaryDirectory(prefix='jakh-report-pdf-') as temporary:
        directory = Path(temporary)
        args = browser_arguments(binary, directory / 'profile')
        # No --no-sandbox, credentials, browser session or user profile is reused.
        # BROWSER_PREEXEC lifts Odoo's inherited address-space cap for the browser only.
        process = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   start_new_session=True, preexec_fn=BROWSER_PREEXEC)
        connection = None
        try:
            port_file = directory / 'profile' / 'DevToolsActivePort'
            while not port_file.is_file():
                if process.poll() is not None or time.monotonic() >= deadline:
                    raise ValueError('chromium-start-failed')
                time.sleep(0.05)
            port_lines = port_file.read_text().splitlines()
            if len(port_lines) != 2 or not port_lines[0].isdigit() or not port_lines[1].startswith('/devtools/browser/'):
                raise ValueError('invalid-local-browser-endpoint')
            # A custom loopback socket prevents proxy/environment routing.
            browser_socket = socket.create_connection(('127.0.0.1', int(port_lines[0])), timeout=5)
            connection = websocket.create_connection('ws://127.0.0.1:%s%s' % tuple(port_lines),
                socket=browser_socket, suppress_origin=True, timeout=5, enable_multithread=False)
            sequence = 0
            def call(method, parameters=None, session=None):
                nonlocal sequence
                sequence += 1
                payload = {'id': sequence, 'method': method, 'params': parameters or {}}
                if session:
                    payload['sessionId'] = session
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ValueError('chromium-timeout')
                connection.settimeout(remaining)
                connection.send(json.dumps(payload))
                while True:
                    response = connection.recv()
                    if not response or len(response) > MAX_PDF * 2:
                        raise ValueError('invalid-browser-response')
                    message = json.loads(response)
                    if message.get('id') != sequence:
                        continue
                    if 'error' in message:
                        raise ValueError('browser-command-failed')
                    return message.get('result', {})
            for source in documents:
                root = lxml_html.document_fromstring(source, parser=lxml_html.HTMLParser(encoding='utf-8', no_network=True))
                paper = json.loads(root.get('data-jakh-paper'))
                direction = root.get('dir', 'ltr')
                def template(kind):
                    nodes = root.xpath('//*[%s]' % (CLASS % kind))
                    inner = ''
                    for node in nodes:
                        node.getparent().remove(node)
                        # Native page-count slots use the browser's trusted counters.
                        for counter in node.xpath('.//span'):
                            classes = counter.get('class', '').split()
                            if 'page' in classes:
                                counter.set('class', 'pageNumber')
                            elif 'topage' in classes:
                                counter.set('class', 'totalPages')
                        inner += etree.tostring(node, encoding='unicode', method='html')
                    counter = '<div dir="ltr" style="text-align:right;font-size:8px;"><span class="pageNumber"></span> / <span class="totalPages"></span></div>' if kind == 'footer' and 'pageNumber' not in inner else ''
                    css = '<style>*{box-sizing:border-box}table{width:100%;border-collapse:collapse}td{vertical-align:top}img{max-height:17mm;max-width:40mm;object-fit:contain}.header,.footer{position:static!important;transform:none!important;margin:0!important}p,ul{margin:0;padding:0}.list-unstyled{list-style:none}.text-center{text-align:center}.w-100{width:100%}.row,.d-flex{display:flex;gap:8px}.col-6{width:50%}.footer img{max-height:6mm}.footer{font-size:8px}</style>'
                    padding = '4mm 8mm 0' if kind == 'header' else '0 8mm 3mm'
                    return css + '<div dir="%s" style="width:100%%;padding:%s;font:9px Arial,sans-serif;text-align:start;">%s%s</div>' % (direction, padding, inner, counter)
                header, footer = template('header'), template('footer')
                target = call('Target.createTarget', {'url': 'about:blank'})['targetId']
                session = call('Target.attachToTarget', {'targetId': target, 'flatten': True})['sessionId']
                call('Page.enable', session=session)
                call('Network.enable', session=session)
                call('Network.setBlockedURLs', {'urls': ['http://*', 'https://*', 'file://*', 'ftp://*', 'ws://*', 'wss://*']}, session)
                frame = call('Page.getFrameTree', session=session)['frameTree']['frame']['id']
                call('Page.setDocumentContent', {'frameId': frame, 'html': etree.tostring(root, encoding='unicode', method='html')}, session)
                call('Runtime.evaluate', {'expression': 'Promise.all([document.fonts.ready,...Array.from(document.images).map(image=>image.complete?Promise.resolve():new Promise(resolve=>{image.onload=resolve;image.onerror=resolve}))])', 'awaitPromise': True, 'returnByValue': True}, session)
                result = call('Page.printToPDF', {'printBackground': True, 'preferCSSPageSize': True,
                    'paperWidth': paper['width'] / 25.4, 'paperHeight': paper['height'] / 25.4,
                    'marginTop': paper['top'] / 25.4, 'marginBottom': paper['bottom'] / 25.4,
                    'marginLeft': paper['left'] / 25.4, 'marginRight': paper['right'] / 25.4,
                    'displayHeaderFooter': True, 'headerTemplate': header, 'footerTemplate': footer}, session)
                pdf = base64.b64decode(result['data'], validate=True)
                if not pdf.startswith(b'%PDF-') or len(pdf) > MAX_PDF:
                    raise ValueError('invalid-pdf')
                parts.append(pdf)
                call('Target.closeTarget', {'targetId': target})
        except websocket.WebSocketException as exc:
            raise ValueError('local-browser-connection-failed') from exc
        finally:
            if connection:
                connection.close()
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill(); process.wait(timeout=5)
    return parts
