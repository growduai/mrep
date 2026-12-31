"""Build a local plugin without requiring the checkout at runtime."""
import shutil
import sys
from pathlib import Path

source = Path(__file__).resolve().parent
target = Path(sys.argv[1])
target.mkdir(parents=True, exist_ok=False)
for name in ('capability.toml', 'render.py', 'README.md'):
    shutil.copy2(source / name, target / name)
shutil.copy2(source.parents[1] / 'repo/aie/src/core.js', target / 'core.mjs')
plan = (source / 'plan.mjs').read_text()
(target / 'plan.mjs').write_text(plan.replace('../../repo/aie/src/core.js', './core.mjs'))
