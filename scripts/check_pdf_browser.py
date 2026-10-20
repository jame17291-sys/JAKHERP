"""Start the report browser exactly as the PDF renderer does, under Odoo's memory cap.

On Linux, Odoo applies limit_memory_hard (RLIMIT_AS, 2.5 GiB by default) to its
own process and the browser inherits it. This check applies the same cap, then
launches through addons/jakh_operations/browser_launch.py with its sandbox on.
It prints the browser's own error output on failure. No network or database.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import platform
import signal
import subprocess
import tempfile
import time

PACKAGE = Path(__file__).resolve().parents[1]
ODOO_DEFAULT_LIMIT = 2560 * 1024 * 1024


def _launcher():
    spec = importlib.util.spec_from_file_location(
        'jakh_browser_launch', PACKAGE / 'addons/jakh_operations/browser_launch.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def start_browser(binary, *, preexec, timeout=45):
    """Return (started, stderr_tail) for one sandboxed headless start."""
    launcher = _launcher()
    with tempfile.TemporaryDirectory(prefix='jakh-pdf-browser-check-') as temporary:
        directory = Path(temporary)
        with (directory / 'stderr.txt').open('w+b') as errors:
            process = subprocess.Popen(launcher.browser_arguments(binary, directory / 'profile'),
                                       stdout=subprocess.DEVNULL, stderr=errors,
                                       start_new_session=True, preexec_fn=preexec)
            deadline = time.monotonic() + timeout
            port_file = directory / 'profile' / 'DevToolsActivePort'
            try:
                while not port_file.is_file():
                    if process.poll() is not None or time.monotonic() >= deadline:
                        errors.seek(0)
                        tail = errors.read().decode(errors='replace').splitlines()[-20:]
                        return False, '\n'.join(tail)
                    time.sleep(0.05)
                return True, ''
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', required=True, type=Path)
    args = parser.parse_args()
    binary = str(args.binary.resolve(strict=True))
    launcher = _launcher()
    if platform.system() == 'Linux':
        import resource
        _soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        cap = ODOO_DEFAULT_LIMIT if hard == resource.RLIM_INFINITY else min(ODOO_DEFAULT_LIMIT, hard)
        resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
        print('Applied the Odoo default address-space cap to this checker process.')
        # Informational: shows the cap is what blocks an unprotected launch.
        unprotected, _tail = start_browser(binary, preexec=None)
        print('Launch without lifting the cap:', 'started' if unprotected else 'failed (expected under the cap)')
    started, tail = start_browser(binary, preexec=launcher.BROWSER_PREEXEC)
    if not started:
        print(tail or 'The browser exited without error output.')
        raise SystemExit('The sandboxed report browser did not start as the renderer launches it.')
    print('Sandboxed report browser started exactly as the PDF renderer launches it.')


if __name__ == '__main__':
    main()
