"""The server name that a historical, hash-pinned release script checks, read from that script.

Those scripts already ran and are kept byte for byte (their SHA-256 is pinned elsewhere), so they keep the name
they were written with. Their tests read it from the script under test rather than writing it again, so new test
code never names the server; current tools read it from private configuration (deploy/CURRENT-RELEASE.md).
"""
from pathlib import Path
import re

CHECK = re.compile(r"gethostname\(\)(?:\.split\('\.'\)\[0\])?\s*!=\s*'([a-z][a-z0-9-]*)'")


def checked_hostname(module):
    """The one machine name `module` (a loaded module) accepts in its `socket.gethostname()` guard."""
    names = set(CHECK.findall(Path(module.__file__).read_text()))
    if len(names) != 1:
        raise AssertionError('%s should check exactly one machine name, found %d' % (module.__file__, len(names)))
    return names.pop()
