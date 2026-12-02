"""Add the live ERP Training Library to the authenticated OPS menu."""
from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()
nav = '      <nav class="nav" aria-label="Main">${NAV.map'
assert source.count(nav) == 1
lines = source.splitlines(keepends=True)
position = next(index for index, line in enumerate(lines) if line.startswith(nav))
original = lines[position]
assert original.count('</nav>') == 1 and '/jakh/help/training' not in source
link = ('<a href="https://demo.jakh.net/jakh/help/training">'
        "${raw(icon('chat'))}<span>ERP Training Library</span></a>")
lines[position] = original.replace('</nav>', link + '</nav>')
path.write_text(''.join(lines))
