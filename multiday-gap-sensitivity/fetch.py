"""Download exact official UCI archive with hash verification."""
import hashlib,urllib.request
from pathlib import Path
URL="https://archive.ics.uci.edu/static/public/235/individual+household+electric+power+consumption.zip"
SHA="9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff"
dst=Path(__file__).parent/"data"/"source.zip"
if dst.exists():
    if hashlib.sha256(dst.read_bytes()).hexdigest()!=SHA:raise ValueError("Existing source archive hash differs")
else:
    with urllib.request.urlopen(URL,timeout=120) as response:source=response.read()
    if hashlib.sha256(source).hexdigest()!=SHA:raise ValueError("Downloaded archive hash differs")
    dst.parent.mkdir(exist_ok=True)
    dst.write_bytes(source)
print("Verified official archive: "+SHA)
