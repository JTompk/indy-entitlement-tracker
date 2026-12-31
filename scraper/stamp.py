"""
Mark every link to our own map code (docs/lib/*.js) with a short code made from its contents, so a browser never pairs a new
page with an old file it had saved. Run it after changing anything in docs/lib, before committing: python3 scraper/stamp.py
"""
import hashlib, re
from pathlib import Path

docs = Path(__file__).resolve().parents[1] / "docs"
OURS = ["atlas", "city3d", "city3d-worker", "flat", "land2d", "lots", "zoning", "filings", "guide"]
LINK = re.compile(r"((?:/lib/|\./)(?:" + "|".join(OURS) + r")\.js)(?:\?v=\w+)?(?=['\"])")

files = [docs / "lib" / f"{n}.js" for n in OURS]
mark = hashlib.sha1("".join(LINK.sub(r"\1", f.read_text()) for f in files).encode()).hexdigest()[:8]
for f in files + sorted(docs.glob("*.html")):
    old = f.read_text()
    new = LINK.sub(rf"\1?v={mark}", old)
    if new != old:
        f.write_text(new)
        print("stamped", f.relative_to(docs))
print("version", mark)
