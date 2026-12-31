"""Forms for never-built projects that need more than a box: the seven Riley towers and the I-69 route.
Adds them to docs/data/project_shapes.json.  python3 scraper/projects/never_shapes.py

Riley Center: 4 Crown Towers (30 floors) and 6 Twin Towers (16 floors) were planned; 2 and 1 were built. Phase 2 was to fill the
blocks east of Alabama Street and phase 3 the triangle between St. Clair Street and Fort Wayne Avenue. The new towers copy the
size of the ones that stand (from the 2025 survey). Which tower went where is our layout.
I-69: up the east side of College Avenue to 30th Street, northeast by Sutherland Avenue and Fall Creek, across the creek east of
Keystone Avenue, then Binford Boulevard to I-465 (IndyStar, Dec 2020). The width is ours.                                      """
import json, math
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "docs/data/project_shapes.json"
LAT = 111132.0
def mx(lat): return 111320.0 * math.cos(math.radians(lat))
def put(at, pts, turn=0.0):
    """meters east and north of a point, turned clockwise by `turn` degrees, to lng/lat"""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return [[round(at[0] + (x * c + y * s) / mx(at[1]), 6), round(at[1] + (y * c - x * s) / LAT, 6)] for x, y in pts]
def rect(x0, y0, x1, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

GRID = 1.3                                   # downtown's streets lean this many degrees clockwise
def crown(at):                               # 30 floors, 278 feet to the roof and 299 to the top; balconies cut the corners
    w, d, n = 13, 12, 3.2
    body = [(-w + n, -d), (w - n, -d), (w - n, -d + n), (w, -d + n), (w, d - n), (w - n, d - n), (w - n, d), (-w + n, d), (-w + n, d - n), (-w, d - n), (-w, -d + n), (-w + n, -d + n)]
    return [dict(r=[put(at, body, GRID)], b=0, h=84.7), dict(r=[put(at, rect(-4.5, -4, 4.5, 4), GRID)], b=84.7, h=91.2)]
def twin(at, turn=0):                        # 16 floors: two slabs side by side, one set forward
    out = []
    for x, y in ((4.3, 17.2), (-4.3, -17.2)):
        out += [dict(r=[put(at, rect(x - 9.3, y - 17.2, x + 9.3, y + 17.2), GRID + turn)], b=0, h=47), dict(r=[put(at, rect(x - 4, y - 5, x + 4, y + 5), GRID + turn)], b=47, h=50.5)]
    return out

def riley():
    crowns = [(-86.15180, 39.77585), (-86.15102, 39.77708)]
    twins = [((-86.15176, 39.77733), 0), ((-86.15100, 39.77603), 0),          # phase 2, east of Alabama Street
             ((-86.15110, 39.77838), 0), ((-86.14995, 39.77838), 0), ((-86.15058, 39.77922), 0)]     # phase 3, the triangle
    phase2 = [[-86.15214, 39.77549], [-86.15070, 39.77551], [-86.15060, 39.77766], [-86.15205, 39.77764]]
    phase3 = [[-86.15186, 39.77796], [-86.14893, 39.77796], [-86.14890, 39.77990], [-86.15035, 39.77990], [-86.15165, 39.77855], [-86.15192, 39.77835]]
    return dict(site=[[phase2], [phase3]], at=[-86.15125, 39.77685], build=[b for c in crowns for b in crown(c)] + [b for t, a in twins for b in twin(t, a)])

ROUTE = [(-86.14190, 39.78380), (-86.14300, 39.78580), (-86.14435, 39.78850), (-86.14440, 39.79500), (-86.14425, 39.80300), (-86.14410, 39.80950), (-86.14370, 39.81230), (-86.14220, 39.81440), (-86.13900, 39.81640), (-86.13560, 39.81870),
         (-86.13190, 39.82230), (-86.12890, 39.82560), (-86.12510, 39.83000), (-86.12160, 39.83420), (-86.11740, 39.83700), (-86.11500, 39.83850), (-86.11060, 39.84230), (-86.10550, 39.84650), (-86.10030, 39.85070), (-86.09820, 39.85250),
         (-86.09640, 39.85480), (-86.09330, 39.85910), (-86.09040, 39.86270), (-86.08850, 39.86470), (-86.08500, 39.86790), (-86.07940, 39.87260), (-86.07540, 39.87610), (-86.06710, 39.88320), (-86.06160, 39.88800), (-86.05840, 39.89075), (-86.05640, 39.89260)]
def smooth(p, n=3):
    for _ in range(n):                       # cut the corners, keep the ends
        q = [p[0]]
        for a, b in zip(p, p[1:]):
            q += [(a[0] * .75 + b[0] * .25, a[1] * .75 + b[1] * .25), (a[0] * .25 + b[0] * .75, a[1] * .25 + b[1] * .75)]
        p = q + [p[-1]]
    return p
def miles(p): return sum(math.hypot((b[0] - a[0]) * mx(a[1]), (b[1] - a[1]) * LAT) for a, b in zip(p, p[1:])) / 1609.344
def side(p, off):                            # the line moved sideways by meters
    out = []
    for i, a in enumerate(p):
        b, c = p[max(0, i - 1)], p[min(len(p) - 1, i + 1)]
        dx, dy = (c[0] - b[0]) * mx(a[1]), (c[1] - b[1]) * LAT
        k = math.hypot(dx, dy)
        out.append([round(a[0] + dy / k * off / mx(a[1]), 6), round(a[1] - dx / k * off / LAT, 6)])
    return out
def ribbon(p, a, b):                         # a strip from a to b meters off the line
    return side(p, a) + side(p, b)[::-1]
def thin(p, m=14):
    out = [p[0]]
    for q in p[1:-1]:
        if math.hypot((q[0] - out[-1][0]) * mx(q[1]), (q[1] - out[-1][1]) * LAT) >= m: out.append(q)
    return out + [p[-1]]

def road(p):
    p = thin(p, 40)
    step, parts = 10, []
    for i in range(0, len(p) - 1, step):     # short pieces, so each stays a simple shape
        q = p[i:i + step + 1]
        parts += [dict(r=[ribbon(q, -21, -5)], b=0, h=1.5), dict(r=[ribbon(q, 5, 21)], b=0, h=1.5)]
    return dict(site=[[ribbon(p, -30, 30)]], at=[round(v, 6) for v in p[len(p) // 2]], build=parts, way=[[round(x, 6), round(y, 6)] for x, y in p])

if __name__ == "__main__":
    d = json.load(open(PATH))
    line = smooth(ROUTE)
    cut = min(range(len(line)), key=lambda i: abs(line[i][1] - 39.8252))      # 38th Street, where I-165 would have ended
    d["nvriley"], d["nvi69"] = riley(), road(line)
    d["nvi165"] = dict(site=[], at=[round(v, 6) for v in line[cut // 2]], way=[[round(x, 6), round(y, 6)] for x, y in thin(line[:cut + 1], 40)])
    PATH.write_text(json.dumps(d, separators=(",", ":")))
    print("I-69 downtown: %.1f miles; I-165: %.1f miles" % (miles(line), miles(line[:cut + 1])))
