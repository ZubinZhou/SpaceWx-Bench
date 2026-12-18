"""From the pinned repository root, build the original multi-score study without editing the checkout."""
from pathlib import Path
import sys,shutil,subprocess as sp
src=Path('experiments/unified/scope').resolve()
root=Path(sys.argv[1]).resolve()
root.mkdir()
for f in ['collect.py','study.py','peak.csv','panels3.py']:shutil.copyfile(src/f,root/f)
shutil.copytree(src/'out',root/'out')
s=(src/'run_all.py').read_text()
cmd='call("cl", "/nologo", "/O2", "/EHsc", "/LD", "engine.cpp")'
assert s.count(cmd)==1
if sys.platform.startswith('linux'):
 s=s.replace(cmd,'call("g++","-O3","-std=c++17","-fPIC","-shared","-D__declspec(x)=","engine.cpp","-o","engine.dll")')
(root/'run.py').write_text(s)
sp.run([sys.executable,'-B',root/'run.py',Path.cwd(),root/'build'],check=True)
