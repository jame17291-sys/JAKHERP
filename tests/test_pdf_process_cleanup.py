"""The PDF renderer leaves no process behind (15 November 2026: 161 zombies in the live service).

A stand-in for Chromium builds the same kind of process tree: helpers in the browser's own
process group that ignore SIGTERM (zygote, renderer) and a crash handler that starts its own
session and exits once the browser is gone. render_parts must stop the whole group, and the
PDF service, when it is PID 1, must reap every orphan while leaving each browser to its owner.
"""
import importlib.util
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / 'addons/jakh_operations'
sys.path.insert(0, str(ADDON))
spec = importlib.util.spec_from_file_location('jakh_pdf_service_cleanup', ADDON / 'pdf_service.py')
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)
browser = service.pdf_browser
LINUX = sys.platform.startswith('linux') and Path('/proc/self/stat').is_file()

# Chromium's shape: a zygote and a renderer in the browser's group that only SIGKILL stops, and a
# crash handler double-forked into its own session that exits when the browser's end of a pipe closes.
FAKE_BROWSER = '''#!{python}
import os, signal, subprocess, sys, time
RECORD = os.environ['JAKH_FAKE_TREE']
ROLE = os.environ.get('JAKH_FAKE_ROLE', 'browser')


def note(role):
    with open(RECORD, 'a') as stream:
        stream.write('%s %d\\n' % (role, os.getpid()))


def spawn(role):
    return subprocess.Popen([sys.executable, __file__], env=dict(os.environ, JAKH_FAKE_ROLE=role))


if ROLE in ('zygote', 'renderer'):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    note(ROLE)
    if ROLE == 'zygote':
        spawn('renderer')
    while True:
        time.sleep(1)

note('browser')
spawn('zygote')
read_end, write_end = os.pipe()
intermediate = os.fork()
if intermediate == 0:
    os.close(write_end)
    os.setsid()
    if os.fork() == 0:
        note('crashpad')
        os.read(read_end, 1)
        os._exit(0)
    os._exit(0)
os.close(read_end)
os.waitpid(intermediate, 0)
deadline = time.time() + 10
while time.time() < deadline and len(open(RECORD).read().split()) < 8:
    time.sleep(0.02)
if os.environ.get('JAKH_FAKE_MODE') == 'crash':
    os._exit(1)
while True:
    time.sleep(1)
'''


def make_fake_browser(folder):
    path = Path(folder) / 'fake-chromium'
    path.write_text(FAKE_BROWSER.format(python=sys.executable))
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def process_state(pid):
    """The process state letter, or None once the process is gone (reaped)."""
    if LINUX:
        try:
            raw = Path('/proc/%d/stat' % pid).read_bytes()
        except OSError:
            return None
        return raw[raw.rindex(b')') + 2:].split()[0].decode()
    result = subprocess.run(['ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True)
    return result.stdout.strip()[:1] or None


def read_tree(record):
    rows = [line.split() for line in Path(record).read_text().splitlines() if line.strip()]
    return {role: int(pid) for role, pid in rows}


def websocket_stub():
    try:
        import websocket  # noqa: F401
        return {}
    except ImportError:  # the fake browser never opens DevTools; render_parts only names the exception
        return {'websocket': types.SimpleNamespace(WebSocketException=type('WebSocketException', (Exception,), {}))}


class BrowserGroupCleanup(unittest.TestCase):
    def run_fake(self, mode):
        folder = tempfile.mkdtemp(prefix='jakh-pdf-tree-')
        record = Path(folder) / 'tree'
        record.write_text('')
        self.addCleanup(self.kill_leftovers, record)
        fake = make_fake_browser(folder)
        with mock.patch.dict(os.environ, {'JAKH_FAKE_TREE': str(record), 'JAKH_FAKE_MODE': mode}), \
                mock.patch.dict(sys.modules, websocket_stub()), \
                mock.patch.object(browser, 'TIMEOUT_SECONDS', 4), mock.patch.object(browser, 'STOP_GRACE_SECONDS', 2), \
                self.assertRaises(ValueError) as refused:
            browser.render_parts([b'<html><body>synthetic</body></html>'], str(fake))
        return str(refused.exception), read_tree(record)

    @staticmethod
    def kill_leftovers(record):
        for pid in read_tree(record).values():
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass

    def assert_nothing_runs(self, tree):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            running = {role: process_state(pid) for role, pid in tree.items() if process_state(pid) not in (None, 'Z')}
            if not running:
                break
            time.sleep(0.1)
        self.assertEqual(running, {}, 'processes of the browser tree still run')

    def check(self, mode):
        reason, tree = self.run_fake(mode)
        self.assertEqual(reason, 'chromium-start-failed')
        self.assertEqual(set(tree), {'browser', 'zygote', 'renderer', 'crashpad'})
        with self.assertRaises(ChildProcessError, msg='the browser itself was reaped by its owner'):
            os.waitpid(tree['browser'], os.WNOHANG)
        self.assert_nothing_runs(tree)
        self.assertEqual(browser.BROWSERS, set())

    def test_a_browser_that_hangs_is_stopped_with_its_whole_group(self):
        self.check('hang')

    def test_a_browser_that_dies_at_start_leaves_no_helper_running(self):
        # As at the pids limit: Chromium exits at start while its helpers stay behind.
        self.check('crash')


REAPER = textwrap.dedent('''
    import importlib.util, json, os, sys, time
    sys.path.insert(0, sys.argv[1])
    spec = importlib.util.spec_from_file_location('svc', sys.argv[1] + '/pdf_service.py')
    svc = importlib.util.module_from_spec(spec); spec.loader.exec_module(svc)
    def exited_child():
        pid = os.fork()
        if pid == 0:
            os._exit(0)
        return pid
    orphans = [exited_child() for _ in range(5)]
    owned = exited_child()
    with svc.pdf_browser.BROWSERS_LOCK:
        svc.pdf_browser.BROWSERS.add(owned)
    time.sleep(0.5)
    linux = svc.processes() is not None
    before = sorted(svc.exited_children(os.getpid())) if linux else None
    children = svc.exited_children if linux else (lambda parent: orphans + [owned])
    reaped = svc.reap_orphans(children)
    left_to_owner = os.waitpid(owned, os.WNOHANG)[0] == owned
    print(json.dumps({'orphans': sorted(orphans), 'owned': owned, 'before': before, 'reaped': sorted(reaped),
                      'left_to_owner': left_to_owner, 'after': svc.exited_children(os.getpid()) if linux else []}))
''')

SUBREAPER = textwrap.dedent('''
    import ctypes, importlib.util, json, os, signal, sys, time, types
    addon, fake, record = sys.argv[1:4]
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER: orphans of this tree come here, as to PID 1
        raise SystemExit('prctl failed')
    try:
        import websocket  # noqa: F401
    except ImportError:
        sys.modules['websocket'] = types.SimpleNamespace(WebSocketException=type('E', (Exception,), {}))
    sys.path.insert(0, addon)
    spec = importlib.util.spec_from_file_location('svc', addon + '/pdf_service.py')
    svc = importlib.util.module_from_spec(spec); spec.loader.exec_module(svc)
    svc.pdf_browser.TIMEOUT_SECONDS, svc.pdf_browser.STOP_GRACE_SECONDS = 4, 2
    svc.start_reaper(interval=0.1)
    os.environ.update(JAKH_FAKE_TREE=record, JAKH_FAKE_MODE=sys.argv[4])
    try:
        svc.pdf_browser.render_parts([b'<html><body>synthetic</body></html>'], fake)
        reason = None
    except ValueError as exc:
        reason = str(exc)
    tree = {role: int(pid) for role, pid in (line.split() for line in open(record) if line.strip())}
    def state(pid):
        try:
            raw = open('/proc/%d/stat' % pid, 'rb').read()
        except OSError:
            return None
        return raw[raw.rindex(b')') + 2:].split()[0].decode()
    deadline = time.time() + 10
    while time.time() < deadline and any(state(pid) for pid in tree.values()):
        time.sleep(0.1)
    left = {role: state(pid) for role, pid in tree.items() if state(pid)}
    zombies = svc.exited_children(os.getpid())
    for pid in tree.values():
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    print(json.dumps({'reason': reason, 'roles': sorted(tree), 'left': left, 'zombies': zombies}))
''')


class Pid1Reaper(unittest.TestCase):
    def test_orphans_are_reaped_and_each_browser_is_left_to_its_owner(self):
        out = subprocess.run([sys.executable, '-B', '-c', REAPER, str(ADDON)], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        result = json.loads(out.stdout.strip().splitlines()[-1])
        self.assertEqual(result['reaped'], result['orphans'])
        self.assertTrue(result['left_to_owner'], 'a browser render_parts still owns is never reaped by the reaper')
        if result['before'] is not None:  # Linux: the real /proc scan saw all six, and none is left
            self.assertEqual(result['before'], sorted(result['orphans'] + [result['owned']]))
            self.assertEqual(result['after'], [])

    @unittest.skipUnless(LINUX, 'child subreapers (PID 1 behaviour for a process tree) exist on Linux only')
    def test_nothing_is_left_as_a_zombie_under_a_pid1_service(self):
        for mode in ('hang', 'crash'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory(prefix='jakh-pdf-pid1-') as folder:
                record = Path(folder) / 'tree'
                record.write_text('')
                fake = make_fake_browser(folder)
                out = subprocess.run([sys.executable, '-B', '-c', SUBREAPER, str(ADDON), str(fake), str(record), mode],
                                     capture_output=True, text=True, timeout=90)
                self.assertEqual(out.returncode, 0, out.stderr)
                result = json.loads(out.stdout.strip().splitlines()[-1])
                self.assertEqual(result['reason'], 'chromium-start-failed')
                self.assertEqual(result['roles'], ['browser', 'crashpad', 'renderer', 'zygote'])
                self.assertEqual(result['left'], {}, 'no process of the tree remains, running or zombie')
                self.assertEqual(result['zombies'], [])


if __name__ == '__main__':
    unittest.main()
