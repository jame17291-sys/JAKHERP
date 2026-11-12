from pathlib import Path
import sys,subprocess
BASE=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base');sys.path.insert(0,str(BASE/'scripts'));import native_staging as s
cfg=s.settings(BASE/'work/cup');sys.exit(subprocess.call([cfg['python'],'-B',sys.argv[1],*sys.argv[2:]],env=s.environment(cfg),cwd=cfg['source']))
