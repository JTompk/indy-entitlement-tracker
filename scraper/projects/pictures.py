"""
Pictures for the 3D map's projects: docs/img/projects/<project id>.webp, and an "img" line in docs/data/projects.json.

    python3 scraper/projects/pictures.py photos_dir

A photo is used where pictures.json lists one: a freely licensed picture, or one we have permission to show, with its credit.
Everything else gets the city's spring 2026 aerial of the site. To add a photo, put the file in photos_dir, add a line to
pictures.json ({"project-id": {"file", "alt", "by", "url"}}) and run this again. News photos and developers' drawings
belong to someone: only use them with permission, and say so in "by".
"""
import io, json, math, sys, time
from pathlib import Path

import requests
from PIL import Image

HERE = Path(__file__).parent
DOCS = HERE.parents[1] / "docs"
AIR = "https://gis.indy.gov/server/rest/services/Imagery/IMAGE2026_SPRING_WebMercator/ImageServer/exportImage"
WIDE = {"claybrooke-emerson": 700, "sabey-data-center": 1500, "westin-airport": 900, "dc-blox-data-center": 650, "iu-residence-hall": 260}
NONE = {"blue-line", "i-69-downtown", "i-165", "crossroads-subway"}                                         # 24 miles long: no one picture of the ground says much
merc = lambda x, y: (math.radians(x) * 6378137, math.log(math.tan(math.pi / 4 + math.radians(y) / 2)) * 6378137)


def aerial(p, shape):
    pts = [merc(*q) for poly in (shape.get("site") or []) for ring in poly for q in ring]
    if not pts or p["id"] in WIDE:
        pts, w = [merc(*p["at"])], WIDE.get(p["id"], 330)
    else:
        span = lambda k: max(q[k] for q in pts) - min(q[k] for q in pts)
        w = max(span(0) * 1.45, span(1) * 1.45 * 1.5, 220)
    cx, cy = ((max(q[k] for q in pts) + min(q[k] for q in pts)) / 2 for k in (0, 1))
    q = dict(bbox=f"{cx - w / 2},{cy - w / 3},{cx + w / 2},{cy + w / 3}", bboxSR=3857, imageSR=3857, size="900,600", format="jpgpng", f="image")
    for t in range(5):
        try:
            return Image.open(io.BytesIO(requests.get(AIR, timeout=60, params=q).content)).convert("RGB")
        except (requests.RequestException, OSError):
            time.sleep(10 * (t + 1))
    raise SystemExit(f"no aerial for {p['id']}")


def main(photos):
    path = DOCS / "data/projects.json"
    d, shapes, own = json.load(open(path)), json.load(open(DOCS / "data/project_shapes.json")), json.load(open(HERE / "pictures.json"))
    out = DOCS / "img/projects"
    out.mkdir(parents=True, exist_ok=True)
    for p in d["projects"]:
        p.pop("img", None)
        f, q = out / (p["id"] + ".webp"), own.get(p["id"])
        if q:
            if (Path(photos) / q["file"]).exists():
                im = Image.open(Path(photos) / q["file"]).convert("RGB")
                im.thumbnail((900, 1000))
                im.save(f, quality=80)
            p["img"] = {"f": f.name, "alt": q["alt"], "by": q["by"], "url": q["url"]}
        elif p["id"] not in NONE:
            if not f.exists():
                aerial(p, shapes.get(p.get("shape")) or {}).save(f, quality=76)
            p["img"] = {"f": f.name, "alt": "The site from the air, spring 2026", "by": "City of Indianapolis"}
    path.write_text('{"checked":' + json.dumps(d["checked"]) + ',"projects":[\n' + ",\n".join(json.dumps(p, ensure_ascii=False) for p in d["projects"]) + "\n]}\n")
    print(sum("img" in p for p in d["projects"]), "pictures")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
