"""Projects that were proposed and never built: adds them to docs/data/projects.json (stage "never").  python3 scraper/projects/never.py
`year` is when it was proposed; leave it out where no source gives one. Then run pictures.py for the site photos."""
import json
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "docs/data/projects.json"
W = "https://en.wikipedia.org/wiki/"
NEVER = [
    dict(id="indiana-tower", name="Indiana Tower", year=1980, area="White River State Park", kind="Observation tower", cost=25, feet=750, shape="nvpelli", at=[-86.172033, 39.767406], who="State of Indiana, architect César Pelli",
         what="A 750-foot stone tower meant to be to Indianapolis what the Gateway Arch is to St. Louis. Visitors could have walked a spiral path 1.75 miles long to the top.",
         now="People said it looked like a corn cob. Neither the state nor private donors would pay for it.",
         src=[["Wikipedia, Indiana Tower", W + "Indiana_Tower"], ["Cooper Hewitt, with Pelli’s drawing", "https://www.cooperhewitt.org/2017/11/29/indiana-tower-an-unrealized-monument/"], ["Design Times, on the corn cob", "https://www.designtimes.com/articles/3995/20240517/magnificent-buildings-envisioned-different-world-never-built.htm"]]),
    dict(id="world-trade-center", name="Indiana World Trade Center", area="Maryland Street, Illinois to Capitol", kind="Office tower", stories=71, shape="nvwtc", at=[-86.16095, 39.765], loose="No height, date or exact spot is confirmed, so the form is 71 floors at a typical office height, set in the middle of the block.",
         what="A 71-floor office tower with about a million square feet. It would have been the tallest building in Indiana.",
         now="Dropped. Skyline fans say officials worried about its shadow on the Statehouse. We haven’t found a news report that confirms it.",
         src=[["SkyscraperPage, canceled buildings", "https://skyscraperpage.com/b91738/indianapolis/world-trade-center"], ["SkyscraperCity, unbuilt Indianapolis", "https://www.skyscrapercity.com/threads/unbuilt-indianapolis-high-rises.1875631/"]]),
    dict(id="symphony-towers", name="Symphony Towers", area="Pennsylvania Street, behind Hilbert Circle Theatre", kind="Apartments or condos", stories=41, shape="nvsymph", at=[-86.156625, 39.767874], loose="No height or date is confirmed, so the form is 41 floors at a typical height on part of the lot.",
         what="A 41-floor residential high-rise listed at 30 to 40 N. Pennsylvania Street.", now="Canceled. We haven’t found when or why.",
         src=[["SkyscraperPage, canceled buildings", "https://skyscraperpage.com/b16846/indianapolis/symphony-towers"]]),
    dict(id="riley-center", name="The rest of Riley Towers", year=1961, area="Alabama Street at North", kind="Apartments", cost=40, homes=1800, at=[-86.15255, 39.776382], who="Riley Center Corporation, architects Perkins and Will",
         what="Riley Towers was meant to be an “apartment city” of ten high-rises with more than 1,800 homes.", now="Three towers opened in 1963. A year later they were half empty, and the other seven were called off.",
         src=[["Encyclopedia of Indianapolis", "https://indyencyclopedia.org/riley-towers/"], ["Wikipedia, Riley Towers", W + "Riley_Towers"]]),
    dict(id="one-market-square", name="One Market Square", year=2004, area="Market and Alabama, the old Market Square Arena site", kind="Condos", cost=140, homes=400, stories=31, at=[-86.15165, 39.76865], who="Market Square Partners",
         what="A 31-story condo tower, with a second one to follow, on the site of the demolished arena.", now="It fell through in 2006 because too few condos sold ahead of time. An apartment tower stands on part of the site now.",
         src=[["IBJ, arena site bids", "https://www.ibj.com/articles/12640-duke-lauth-mansur-join-msa-site-fray"], ["IBJ, the deadline", "https://www.ibj.com/articles/11980-market-square-development-deadline-looming"]]),
    dict(id="penn-centre", name="Penn Centre", year=2007, area="Pennsylvania Street, Maryland to Georgia", kind="Hotels and condos", cost=135, homes=64, rooms=390, stories=28, shape="nvpenn", at=[-86.156854, 39.764923], who="J. Greg Allen",
         what="Two towers of 28 and 17 floors across from the fieldhouse, with a Le Méridien hotel, an Aloft hotel, condos and restaurants.", now="The preservation commission approved it, then the recession hit and the developer couldn’t get financing.",
         src=[["IBJ, the plan", "https://www.ibj.com/articles/13032-downtown-hotel-towers-in-works"], ["IBJ, what happened to it", "https://www.ibj.com/articles/48852-two-hotel-tower-proposed-across-from-fieldhouse"]]),
    dict(id="legends-district", name="Legends District SoDo", year=2007, area="South Street, Madison to Pennsylvania", kind="Entertainment district", cost=480, homes=200, rooms=500, at=[-86.1571, 39.76085], who="Ryan Zickler",
         what="Eleven acres south of South Street with condos, up to three hotels, shops and a 3,400-seat theater.", now="It didn’t survive the recession, and the owners put their first lot up for sale.",
         src=[["IBJ, the plan", "https://www.ibj.com/articles/9075-exclusive-480m-downtown-project-in-works"], ["IBJ, looking back", "https://www.ibj.com/articles/20724-buckingham-thinks-big-with-plans-for-downtown-development"]]),
    dict(id="ralston-square", name="Ralston Square", year=2007, area="South Street, Meridian to Pennsylvania", kind="Hotel and condos", cost=60, homes=55, rooms=150, shape="nvralston", at=[-86.157144, 39.761764], who="Urban Space Commercial Properties",
         what="A hotel, condos, shops and a 617-space garage on a parking lot, named for the man who laid out the city, Alexander Ralston.", now="It stalled in the recession.",
         src=[["IBJ, development in 2007", "https://ibj.com/topics/urban-development/page/24"], ["IBJ, looking back", "https://www.ibj.com/articles/20724-buckingham-thinks-big-with-plans-for-downtown-development"]]),
    dict(id="justice-center-gm", name="Justice center at the GM site", year=2013, area="Old GM stamping plant, White River Parkway", kind="Courts and jail", at=[-86.1788, 39.7615], who="Mayor Greg Ballard and WMB Heartland Justice Partners",
         what="Courts, jails and sheriff’s offices on one campus, built and run by a private group for 35 years at a price of about $1.6 billion.", now="The City-County Council declined to vote on it in June 2015.",
         src=[["WFYI, June 2015", "https://www.wfyi.org/news/articles/city-county-council-declines-to-approve-new-criminal-justice-center"], ["IBJ, how it fell apart", "https://www.ibj.com/articles/56376-top-stories-justice-center-project-falls-apart"]]),
    dict(id="i-69-downtown", name="I-69 to downtown", area="Castleton to the North Split", kind="Highway", at=[-86.058624, 39.890667],
         what="I-69 was planned to keep going past I-465, through the northeast side to the I-65 and I-70 split downtown.", now="Neighborhoods along the way fought it, and it stopped at I-465. Unused ramps for it sat at the North Split for decades.",
         src=[["AARoads, Indianapolis", "https://aaroads.com/indiana/indianapolis"], ["IBJ, on the unused ramps", "https://www.ibj.com/articles/13407-half-billion-dollar-traffic-plan-considered-for-northeast-side"]]),
    dict(id="i-165", name="I-165", year=1978, area="The North Split to 38th Street", kind="Highway", at=[-86.145071, 39.780713],
         what="A shorter highway from the I-65 and I-70 split north to 38th Street, proposed in place of the I-69 extension.", now="Some local officials decided the existing roads were enough, and it was withdrawn in July 1981.",
         src=[["America’s Canceled Highways", "https://americascanceledhighways.com/2018/11/18/short-term-thinking-indianapolis-and-the-plan-for-i-165"]]),
    dict(id="crossroads-subway", name="Crossroads of America plan", year=1953, area="Downtown", kind="Downtown plan and subway", at=[-86.158047, 39.768527], who="Architect Edward Pierre",
         what="A plan to remake downtown with a subway, four big parking centers, open-air cafés and a transportation hub at Union Station.", now="It stayed on paper, apart from a mall by the Statehouse that was partly built in the 1990s.",
         src=[["Historic Indianapolis, roads not taken", "https://historicindianapolis.com/indianapolis-collected-relics-of-the-roads-not-taken/"]]),
    dict(id="lockerbie-fair", name="Lockerbie Fair", year=1936, area="Lockerbie Square", kind="Theme park", at=[-86.14782, 39.772224], who="Architect Edward Pierre",
         what="A Victorian theme park in what is now Lockerbie Square, with horses and carriages and copies of lost landmarks. Historic houses on New York Street would have come down for parking.", now="The idea came back in 1960 with the mayor’s support, but it was never built. The neighborhood was saved instead.",
         src=[["Historic Indianapolis, roads not taken", "https://historicindianapolis.com/indianapolis-collected-relics-of-the-roads-not-taken/"]]),
    dict(id="union-station-heliport", name="Union Station heliport", year=1958, area="Union Station", kind="Heliport and transit hub", at=[-86.159588, 39.763206], who="Metropolitan Planning Department",
         what="The city’s 1958 downtown plan would have replaced Union Station with a heliport and transportation hub, and City Market with a cube-shaped building.", now="Union Station and City Market both still stand.",
         src=[["Historic Indianapolis, roads not taken", "https://historicindianapolis.com/indianapolis-collected-relics-of-the-roads-not-taken/"]]),
]

if __name__ == "__main__":
    d = json.load(open(PATH))
    old = {p["id"]: p for p in d["projects"] if p["stage"] == "never"}
    keep = [p for p in d["projects"] if p["stage"] != "never"]
    new = [{"id": p["id"], "name": p["name"], "stage": "never", **{k: v for k, v in p.items() if k not in ("id", "name")}, **({"img": old[p["id"]]["img"]} if "img" in old.get(p["id"], {}) else {})} for p in NEVER]
    PATH.write_text('{"checked":' + json.dumps(d["checked"]) + ',"projects":[\n' + ",\n".join(json.dumps(p, ensure_ascii=False) for p in keep + new) + "\n]}\n")
    print(len(keep), "projects and", len(new), "never built")
