"""Run the original Beta 1.0 regressions from their expected working directory."""
from pathlib import Path
import os, subprocess, sys
root = Path(__file__).resolve().parents[1]
src = root / 'src'
tests = root / 'tests'
env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(src), str(tests), os.environ.get('PYTHONPATH', '')]))
names = sorted(p.name for p in tests.glob('*.py') if p.name != 'run_tests.py')
failed = []
for name in names:
    print(f'=== {name} ===', flush=True)
    result = subprocess.run([sys.executable, str(tests / name)], cwd=src, env=env)
    if result.returncode:
        failed.append(name)
print(f'{len(names)-len(failed)}/{len(names)} scripts passed; failed: {failed}')
raise SystemExit(bool(failed))
