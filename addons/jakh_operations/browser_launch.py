"""Sandboxed headless browser launch for governed PDF reports; no Odoo dependency.

Kept separate so CI can start the browser exactly as the report renderer does.
"""
import platform

try:
    import resource
except ImportError:  # Not available on non-POSIX platforms.
    resource = None


def browser_arguments(binary, profile):
    """Offline, sandboxed headless arguments. Never add --no-sandbox."""
    return [binary, '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
            '--disable-background-networking', '--disable-component-update', '--disable-default-apps',
            '--disable-sync', '--disable-domain-reliability', '--disable-client-side-phishing-detection',
            '--metrics-recording-only', '--password-store=basic',
            '--disable-features=Translate,MediaRouter,OptimizationHints,AutofillServerCommunication',
            '--host-resolver-rules=MAP * ~NOTFOUND', '--proxy-server=http://127.0.0.1:9',
            '--proxy-bypass-list=<-loopback>', '--remote-debugging-address=127.0.0.1',
            '--remote-debugging-port=0', '--user-data-dir=%s' % profile, 'about:blank']


def lift_address_space_limit():
    """Run in the browser child process only, before it starts.

    On Linux, Odoo's limit_memory_hard sets RLIMIT_AS (2.5 GiB by default) and
    child processes inherit it. Chromium reserves more than 8 GiB of virtual
    address space at start-up and exits under that cap; Odoo's own test browser
    lifts it the same way (odoo/tests/common.py). Only the soft limit is raised,
    to the existing hard limit, which an unprivileged process may always do.
    """
    _soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    resource.setrlimit(resource.RLIMIT_AS, (hard, hard))


BROWSER_PREEXEC = lift_address_space_limit if resource is not None and platform.system() == 'Linux' else None
