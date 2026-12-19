"""Check exact installed numerical package versions against requirements.txt."""
from pathlib import Path
from importlib.metadata import version,PackageNotFoundError
import platform,sys
root=Path(__file__).resolve().parents[1]
required=(root/'.python-version').read_text().strip()
issues=[]
if platform.python_version()!=required:issues.append(f'Python {platform.python_version()} != {required}')
for line in (root/'requirements.txt').read_text().splitlines():
    line=line.strip()
    if not line or line.startswith('#'):continue
    name,want=line.split('==',1)
    try:actual=version(name)
    except PackageNotFoundError:actual='missing'
    if actual!=want:issues.append(f'{name}: {actual} != {want}')
if issues:sys.exit('Environment mismatch:\n'+'\n'.join(issues))
print('Exact Python and numerical package versions match requirements.txt')
