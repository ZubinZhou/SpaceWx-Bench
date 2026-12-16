"""Verify the distribution or run the offline participant example."""
import hashlib,sys,subprocess,zipfile,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
for line in (root/'SHA256SUMS').read_text(encoding='utf8').splitlines():
    digest,name=line.split("  ",1)
    if hashlib.sha256((root/name).read_bytes()).hexdigest()!=digest:
        raise ValueError(name)
print("File verification passed",flush=True)
if sys.argv[1:]==["demo"]:
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(root/"kits/SpaceWx-Bench-Decisions.zip") as z:
            z.extractall(tmp)
        subprocess.run([sys.executable,"-IBS","experiments/decisions/participant.py","reference",str(Path("demo").resolve())],cwd=tmp,check=True)
elif sys.argv[1:]:
    raise SystemExit("Usage: python replay.py [demo]")
