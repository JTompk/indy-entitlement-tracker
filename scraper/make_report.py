#!/usr/bin/env python3
"""Assemble docs/report.html. The site header and the mile-measuring maths are
lifted verbatim from parking.html so the two pages cannot drift apart at birth."""
import re, sys
SRC = sys.argv[1]            # path to docs/parking.html
OUT = sys.argv[2]
p = open(SRC, encoding='utf-8').read()

def between(s, a, b, keep_b=False):
    i = s.index(a); j = s.index(b, i)
    return s[i:j + (len(b) if keep_b else 0)]

def fn(name):
    """source of a top-level function, by brace matching"""
    m = re.search(r'^(async )?function ' + re.escape(name) + r'\(', p, re.M)
    assert m, name
    i = m.start(); k = p.index('{', p.index(')', i)); depth = 0
    for j in range(k, len(p)):
        c = p[j]
        if c == '{': depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0: return p[i:j + 1]
    raise ValueError(name)

HEADER_CSS = between(p, '  /* ---------- site header: identical', '</style>')
NAV = between(p, '<header class="topbar" id="topbar">', '</header>', True)
last = p.rindex('<script>'); MENU_JS = p[last:p.index('</script>', last) + len('</script>')]
GEOM = '\n'.join(fn(n) for n in ('decodeRing', 'lotLatLngs', 'grid', 'toXY', 'ringArea', 'circlePoly',
                                  'clipRing', 'pointInRing', 'measure', 'roundStalls', 'decodeScore', 'scoreAt', 'scoreBand', 'scoreColor', 'cityGeocode', 'findAddress', 'censusGeocode', 'nominatim'))

T = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#232320">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon-32.png" type="image/png" sizes="32x32">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<title>Your mile: a report for any Indianapolis address — IndyIMBY</title>
<meta name="description" content="Type an address and get one page on the mile around it: what is proposed and permitted nearby, what the zoning allows on the lot, how much of the land is parking, and who decides.">
<meta property="og:site_name" content="IndyIMBY">
<meta property="og:type" content="website">
<meta property="og:title" content="Your mile: a report for any Indianapolis address">
<meta property="og:description" content="What is proposed and permitted nearby, what the zoning allows on the lot, how much of the land is parking, and who decides.">
<meta property="og:image" content="https://indyimby.com/static/og-card.png">
<meta property="og:url" content="https://map.indyimby.com/report">
<meta name="twitter:card" content="summary_large_image">
<meta name="robots" content="noindex">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Jost:wght@400;500;600&family=Fraunces:opsz,wght@9..144,400;9..144,500;9..144,600&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
  :root{
    --ink:#232320; --paper:#FBFBF8; --accent:#FAD980; --accent-tint:#FDF2D7;
    --blue:#2378C3; --gold:#E5A000; --red:#E9695F; --red-deep:#C4483D;
    --ink-soft:#6E6E68; --hairline:#E3E2DB;
  }
  *{box-sizing:border-box;margin:0}
  [hidden]{display:none!important}
  body{font-family:'Fraunces',Georgia,serif;color:var(--ink);background:var(--paper);-webkit-font-smoothing:antialiased;line-height:1.6}
  a{color:inherit}
  .rep{max-width:880px;margin:0 auto;padding:44px 24px 72px}
  .eyebrow{font-family:'Jost',sans-serif;font-size:11px;font-weight:500;letter-spacing:.24em;text-transform:uppercase;color:var(--ink-soft)}
  h1{font-size:clamp(28px,4.4vw,42px);font-weight:500;line-height:1.1;letter-spacing:-.02em;margin:10px 0 10px}
  .rep-sub{font-family:'Jost',sans-serif;font-size:15px;color:var(--ink-soft);max-width:60ch}
  .rep-actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:18px}
  .btn{font-family:'Jost',sans-serif;padding:10px 16px;border:1px solid var(--ink);background:var(--paper);color:var(--ink);font-size:11px;font-weight:500;letter-spacing:.14em;text-transform:uppercase;cursor:pointer;border-radius:0;text-decoration:none;display:inline-block}
  .btn.solid{background:var(--ink);color:var(--paper)}
  .btn:hover{background:var(--accent);color:var(--ink)}

  /* ask for an address */
  #ask{max-width:640px}
  .addrrow{display:flex;margin-top:22px}
  .addrrow input{font-family:'Jost',sans-serif;flex:1;min-width:0;padding:13px 14px;font-size:16px;border:1px solid var(--ink);border-right:none;border-radius:0;background:var(--paper);color:var(--ink);-webkit-appearance:none;appearance:none}
  .addrrow input:focus{outline:2px solid var(--ink);outline-offset:-1px}
  .addrrow button{font-family:'Jost',sans-serif;padding:0 20px;border:1px solid var(--ink);background:var(--ink);color:var(--paper);font-size:12px;font-weight:500;letter-spacing:.16em;text-transform:uppercase;cursor:pointer;border-radius:0;white-space:nowrap}
  .addrrow button:hover{background:var(--accent);color:var(--ink)}
  .hint{font-family:'Jost',sans-serif;font-size:13px;color:var(--ink-soft);margin-top:9px}
  #status{font-family:'Jost',sans-serif;font-size:14px;margin-top:22px;padding:12px 14px;border:1px solid var(--ink);background:var(--accent-tint)}

  /* at a glance */
  .glance{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));border-top:1px solid var(--ink);border-bottom:1px solid var(--ink);margin:30px 0 0}
  .tile{padding:20px 14px 18px;border-right:1px solid var(--hairline);text-decoration:none;display:block}
  .tile:last-child{border-right:none}
  a.tile:hover{background:var(--accent)}
  .tile b{display:block;font-family:'Jost',sans-serif;font-weight:500;font-size:clamp(24px,3.2vw,34px);line-height:1.05;letter-spacing:.005em;color:var(--blue)}
  .tile.park b{color:var(--red-deep)} .tile.ink b{color:var(--ink)}
  .tile span{display:block;font-family:'Jost',sans-serif;font-size:10.5px;font-weight:500;letter-spacing:.16em;text-transform:uppercase;color:var(--ink-soft);margin-top:9px;line-height:1.45}

  #rmap{height:420px;background:#EFEEE8;border:1px solid var(--ink);margin-top:26px}
  #rmapPrint{display:none;width:100%;border:1px solid var(--ink);margin-top:26px}
  .legend{font-family:'Jost',sans-serif;font-size:12.5px;display:flex;flex-wrap:wrap;gap:4px 20px;margin-top:10px;color:var(--ink)}
  .legend span{display:inline-flex;align-items:center;gap:7px}
  .legend i{width:11px;height:11px;border-radius:50%;display:inline-block}
  .legend i.sq{border-radius:0}

  section{margin-top:46px;scroll-margin-top:96px}
  h2{font-size:26px;font-weight:500;line-height:1.15;letter-spacing:-.01em;display:table;
    background:linear-gradient(transparent 58%,var(--accent) 58%,var(--accent) 94%,transparent 94%);padding:0 8px 2px;margin-left:-8px}
  .lede{font-family:'Jost',sans-serif;font-size:15.5px;line-height:1.6;margin-top:14px;max-width:68ch}
  .lede b{font-weight:600}
  h3{font-family:'Jost',sans-serif;font-size:11px;font-weight:500;letter-spacing:.22em;text-transform:uppercase;color:var(--ink);margin:26px 0 4px;padding-bottom:7px;border-bottom:1px solid var(--ink)}
  .plist{list-style:none;padding:0}
  .plist li{display:grid;grid-template-columns:14px 1fr auto;gap:4px 12px;align-items:baseline;padding:13px 0;border-bottom:1px solid var(--hairline)}
  .plist .dot{width:10px;height:10px;border-radius:50%;margin-top:6px}
  .p-what{font-size:17px;font-weight:500;line-height:1.3}
  .p-meta{font-family:'Jost',sans-serif;font-size:13px;color:var(--ink-soft);grid-column:2;line-height:1.5}
  .p-meta a{color:var(--ink);text-decoration-color:var(--accent);text-decoration-thickness:2px;text-underline-offset:2px}
  .p-when{font-family:'IBM Plex Mono',monospace;font-size:12px;color:var(--ink);white-space:nowrap;text-align:right}
  .more{font-family:'Jost',sans-serif;font-size:13.5px;margin-top:12px}
  .alert{margin-top:26px;padding:20px 22px 18px;background:var(--accent);border:1px solid var(--ink)}
  .alert h3{font-family:'Fraunces',serif;font-size:21px;font-weight:500;line-height:1.25;margin:0;padding:0;border:0;text-transform:none;letter-spacing:0;color:var(--ink)}
  .alert p{font-family:'Jost',sans-serif;font-size:14px;line-height:1.55;margin:6px 0 0;max-width:60ch}
  .alertrow{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}
  .alertrow input[type=email]{flex:1 1 240px;min-width:0;font:400 16px 'Jost',sans-serif;padding:10px 12px;border:1px solid var(--ink);background:var(--paper);color:var(--ink);border-radius:0}
  .alertrow input[type=email]:focus{outline:2px solid var(--ink);outline-offset:1px}
  .alert .alertnote{font-size:12px;color:var(--ink);opacity:.8;margin-top:10px}
  .more a{text-decoration-color:var(--accent);text-decoration-thickness:2px;text-underline-offset:3px}
  .empty{font-family:'Jost',sans-serif;font-size:14.5px;color:var(--ink-soft);padding:14px 0;border-bottom:1px solid var(--hairline)}

  .uses{width:100%;border-collapse:collapse;font-family:'Jost',sans-serif;font-size:14.5px;margin-top:6px}
  .uses td{padding:10px 0;border-bottom:1px solid var(--hairline);vertical-align:baseline}
  .uses td:last-child{text-align:right;font-weight:500;white-space:nowrap;padding-left:14px}
  .v-P{color:var(--blue)} .v-S{color:#9A6F00} .v-N,.v-V{color:var(--red-deep)} .v-A{color:var(--ink-soft)}
  .r-score{display:flex;align-items:center;gap:14px;margin-top:16px;padding:14px 18px;max-width:520px;background:var(--ink);color:var(--paper)}
  .r-score[hidden]{display:none}
  .r-score-n{font-family:'Jost',sans-serif;font-size:44px;font-weight:500;line-height:1;letter-spacing:-.02em;color:var(--accent);min-width:1.3em;text-align:center}
  .r-score-t{display:flex;flex-direction:column;gap:2px;font-family:'Jost',sans-serif;line-height:1.3}
  .r-score-t b{font-size:10px;font-weight:500;letter-spacing:.22em;text-transform:uppercase;opacity:.75}
  .r-score-t span{font-family:'Fraunces',serif;font-size:18px;font-weight:500}
  .r-score-t small{font-size:11.5px;opacity:.85}
  .r-why{max-width:520px;font-family:'Jost',sans-serif;font-size:13px;line-height:1.55;border:1px solid var(--ink);border-top:none;padding:0 14px}
  .r-why[hidden]{display:none}
  .r-why summary{cursor:pointer;padding:9px 0;font-size:11px;font-weight:500;letter-spacing:.16em;text-transform:uppercase}
  .r-why p{margin:0 0 10px}
  .r-why .bands{list-style:none;margin:0 0 12px;padding:0}
  .r-why .bands li{display:flex;align-items:center;gap:8px;padding:3px 0}
  .r-why .bands i{width:11px;height:11px;border:1px solid var(--ink);flex:none}
  .r-why .bands b{font-weight:500;min-width:5.6em}
  @media print{ .r-score{background:none!important;color:var(--ink);border:1.5px solid var(--ink)} .r-score-n{color:var(--ink)!important} }
  .pk{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0;border-top:1px solid var(--hairline);border-bottom:1px solid var(--hairline);margin-top:18px}
  .pk div{padding:16px 14px 14px 0}
  .pk b{display:block;font-family:'Jost',sans-serif;font-weight:500;font-size:26px;line-height:1.1}
  .pk span{display:block;font-family:'Jost',sans-serif;font-size:12.5px;color:var(--ink-soft);margin-top:5px}
  .who{font-family:'Jost',sans-serif;font-size:15px;margin-top:8px}
  .who div{display:grid;grid-template-columns:190px 1fr;gap:12px;padding:10px 0;border-bottom:1px solid var(--hairline)}
  .who div span:first-child{font-size:11px;font-weight:500;letter-spacing:.18em;text-transform:uppercase;color:var(--ink-soft);padding-top:3px}
  .who a{text-decoration-color:var(--accent);text-decoration-thickness:2px;text-underline-offset:2px}
  .todo{font-family:'Jost',sans-serif;font-size:15px;line-height:1.6;margin-top:12px;padding-left:20px}
  .todo li{margin-bottom:8px}
  .todo a{text-decoration-color:var(--accent);text-decoration-thickness:2px;text-underline-offset:2px}
  .fine{font-family:'Jost',sans-serif;font-size:11.5px;line-height:1.65;color:var(--ink-soft);margin-top:44px;padding-top:14px;border-top:1px solid var(--ink)}
  .fine a{color:var(--ink)}
  .printhead{display:none}

  @media (max-width:700px){
    .rep{padding:30px 20px 56px}
    .glance{grid-template-columns:repeat(2,minmax(0,1fr))}
    .tile:nth-child(even){border-right:none} .tile:nth-child(-n+4){border-bottom:1px solid var(--hairline)}
    .tile:last-child{grid-column:1/-1}
    #rmap{height:340px}
    .plist li{grid-template-columns:14px 1fr}
    .p-when{grid-column:2;text-align:left}
    .pk{grid-template-columns:1fr} .pk div{border-bottom:1px solid var(--hairline);padding:12px 0} .pk div:last-child{border-bottom:none}
    .who div{grid-template-columns:1fr;gap:2px}
  }
  @media print{
    .topbar,.no-print,.leaflet-control-container{display:none!important}
    body{padding-top:0!important;background:#fff}
    .rep{max-width:none;padding:0}
    .printhead{display:block;font-family:'Jost',sans-serif;font-weight:600;font-size:13px;letter-spacing:.12em;margin-bottom:14px}
    body.snap #rmap{display:none!important}
    body.snap #rmapPrint{display:block}
    .plist li,.glance,.uses tr,.pk,.who div{break-inside:avoid}
    h2,h3{break-after:avoid}
    section{margin-top:30px}
    h2{background:none;padding:0;margin-left:0;border-bottom:2px solid #232320}
    a{text-decoration:none}
  }

@@HEADER_CSS@@</style>
</head>
<body>

@@NAV@@

<main class="rep">
  <div class="printhead">INDYIMBY // indyimby.com</div>

  <div id="ask" hidden>
    <div class="eyebrow">Your mile // report</div>
    <h1>One page on the mile around any address.</h1>
    <p class="rep-sub">What is proposed and permitted nearby, what the zoning allows on the lot, how much of the land is parking, and who decides.</p>
    <form class="addrrow" id="askForm" autocomplete="off">
      <input type="search" id="askAddr" placeholder="e.g. 1505 N Delaware St" aria-label="Street address in Marion County" required>
      <button type="submit">Build it</button>
    </form>
    <p class="hint" id="askHint">Any address in Marion County. Nothing you type is stored.</p>
  </div>

  <div id="status" hidden role="status"></div>

  <article id="report" hidden>
    <header>
      <div class="eyebrow">Your mile // report</div>
      <h1 id="rLabel"></h1>
      <p class="rep-sub" id="rSub"></p>
      <div class="rep-actions no-print">
        <button class="btn solid" id="printBtn" type="button">Print or save as PDF</button>
        <button class="btn" id="copyBtn" type="button">Copy a link to this report</button>
        <a class="btn" href="/report">Another address</a>
      </div>
    </header>

    <div class="glance">
      <a class="tile" href="#secProposals"><b id="gCount">–</b><span>proposals within a mile, past 12 months</span></a>
      <a class="tile ink" href="#secProposals"><b id="gNext">–</b><span id="gNextL">next hearing nearby</span></a>
      <a class="tile" href="#secPermits"><b id="gPermits">–</b><span id="gPermitsL">addresses with building permits</span></a>
      <a class="tile park" href="#secParking"><b id="gPark">–</b><span>of the land is surface parking lot</span></a>
      <a class="tile ink" href="#secLot"><b id="gZone">–</b><span>zoning on this lot</span></a>
    </div>

    <div id="rmap"></div>
    <img id="rmapPrint" alt="Map of the mile around this address">
    <div class="legend" id="legend"></div>

    <section id="secProposals">
      <h2>What&rsquo;s proposed near you</h2>
      <p class="lede" id="pLede"></p>
      <h3>Coming up</h3>
      <ul class="plist" id="pUpcoming"></ul>
      <h3 id="pRecentH">Heard in the past 12 months</h3>
      <ul class="plist" id="pRecent"></ul>
      <p class="more" id="pMore"></p>
      <form class="alert no-print" id="alertForm" method="post" target="_blank"
            action="https://buttondown.com/api/emails/embed-subscribe/jefferytompkins">
        <h3>Get an email when something new is filed in this mile</h3>
        <p>An alert goes out when a new proposal near here is put on a city hearing agenda. It comes with the Monday digest.</p>
        <div class="alertrow">
          <input type="email" name="email" id="alertEmail" placeholder="you@example.com" aria-label="Your email address" autocomplete="email" required>
          <input type="hidden" name="metadata__cell" id="alertCell" value="">
          <button type="submit" class="btn solid">Send me alerts</button>
        </div>
        <p class="alertnote">We keep your email and a map square about half a mile across, never the address you looked up, so an alert can reach a little past a mile. Unsubscribe from any email.</p>
      </form>
    </section>

    <section id="secPermits">
      <h2>What&rsquo;s been permitted near you</h2>
      <p class="lede" id="bLede"></p>
      <h3 id="bLinkedH" hidden>Permits where a case was also filed</h3>
      <ul class="plist" id="bLinked"></ul>
      <h3 id="bRecentH" hidden>Latest building permits</h3>
      <ul class="plist" id="bRecent"></ul>
      <p class="more" id="bMore"></p>
    </section>

    <section id="secLot">
      <h2>What the rules allow on this lot</h2>
      <p class="lede" id="lLede">Looking up the zoning&hellip;</p>
      <table class="uses" id="lUses"></table>
      <p class="more no-print" id="lMore"></p>
    </section>

    <section id="secParking">
      <h2>Parking in your mile</h2>
      <div class="r-score" id="kScore" hidden>
        <div class="r-score-n" id="kScoreN"></div>
        <div class="r-score-t"><b>Parking Score</b><span id="kScoreBand"></span>
          <small>Out of 100. Higher is not better: it means more of this mile is parking lot.</small></div>
      </div>
    <details class="r-why no-print" id="rWhy" hidden>
      <summary>What the score means</summary>
      <p>The Parking Score ranks the mile around an address by how much of its land is surface parking lot, against the mile around every Marion County resident. A 91 means more lot than 91% of the county lives with.</p>
      <p><b>A high score is not a good score.</b> Every acre under a parking lot is an acre that is not homes, shops or parks. A low score is not automatically good either: it can mean a compact neighborhood, or open farmland.</p>
      <ul class="bands">
        <li><i style="background:#E9695F"></i><b>90 to 100</b> Sea of asphalt</li>
        <li><i style="background:#E9695F"></i><b>70 to 89</b> Parking-heavy</li>
        <li><i style="background:#FAD980"></i><b>40 to 69</b> About typical for Indy</li>
        <li><i style="background:#FBFBF8"></i><b>15 to 39</b> Lightly paved</li>
        <li><i style="background:#FBFBF8"></i><b>0 to 14</b> Hardly any lots</li>
      </ul>
    </details>
      <p class="lede" id="kLede"></p>
      <div class="pk" id="kTiles"></div>
      <p class="more no-print" id="kMore"></p>
    </section>

    <section id="secWho">
      <h2>Who decides, and who to talk to</h2>
      <div class="who" id="wList"></div>
      <p class="lede">Rezonings are heard first by the Hearing Examiner and decided by the Metropolitan Development Commission. Variances and special exceptions go to one of three Boards of Zoning Appeals. New subdivisions go to the Plat Committee, and work in historic districts to the Indianapolis Historic Preservation Commission. Hearings are held at the City-County Building.</p>
    </section>

    <section id="secNext" class="no-print">
      <h2>What you can do</h2>
      <ol class="todo">
        <li>Read the proposals near the top. Each one links to the city agenda it appears on.</li>
        <li>If one matters to you, <a href="https://indyimby.com/how-to-testify/">show up and say so</a>. Two minutes at the microphone counts.</li>
        <li><a href="#alertForm">Sign up for alerts</a> so new filings in this mile reach you.</li>
        <li>Send this report to a neighbor with the link button at the top.</li>
      </ol>
    </section>

    <p class="fine" id="fine"></p>
  </article>
</main>

<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/protomaps-leaflet@5.1.0/dist/protomaps-leaflet.js"></script>
<script>
/* ================= REPORT =================
   One page on the mile around a point: /report?at=lat,lng&label=...
   Everything is assembled here in the browser from the same files the maps
   use, plus four point look-ups against the City's GIS. Nothing is stored.   */
const CFG = {
  nseg: 180,
  basemap: {url:'https://map.indyimby.com/data/indy.pmtiles', flavor:'light', lang:'en', maxDataZoom:15, maxZoom:19},
  gis: 'https://gis.indy.gov/server/rest/services/',
  zoning: 'MapIndy/Zoning/MapServer/6',
  council: 'OpenData/OpenData_Political/MapServer/1',
  township: 'OpenData/OpenData_Boundaries/MapServer/8',
  hood: 'OpenData/OpenData_Boundaries/MapServer/10',
  orgs: 'OpenData/OpenData_Boundaries/MapServer/4',
  /* the handful of uses most people ask about; ids from data/use_matrix.json */
  uses: ['sf_detached','adu','duplex','triplex_fourplex','townhomes','apartments','corner_store','restaurant','childcare_center','office_small'],
};
const TYPE_COLOR = {'Rezoning':'#E9695F','Variance / Special Exception':'#2378C3','Plat / Subdivision':'#4F8A5B','Historic (IHPC)':'#7A5C3E',
  'Modification':'#8A5A44','Commitment / Covenant':'#8C9196','Approval / Appeal':'#8C9196','Tax incentive':'#E5A000','MDC Resolution':'#9A8AB5',
  'Development Plan':'#8A6FB0','DMD contract':'#7a7a7a','Other':'#6B7280'};
const TYPE_PLAIN = {'Rezoning':'Rezoning','Variance / Special Exception':'Variance or special exception','Plat / Subdivision':'New subdivision (plat)',
  'Historic (IHPC)':'Historic district review','Modification':'Change to an earlier approval','Commitment / Covenant':'Change to commitments on a site',
  'Approval / Appeal':'Approval or appeal','Tax incentive':'Tax incentive','MDC Resolution':'Commission resolution','Development Plan':'Development plan','DMD contract':'City contract','Other':'Other filing'};
const TYPE_PLURAL = {'Rezoning':'rezonings','Variance / Special Exception':'variances or special exceptions','Plat / Subdivision':'new subdivisions',
  'Historic (IHPC)':'historic district reviews','Modification':'changes to earlier approvals','Commitment / Covenant':'changes to site commitments',
  'Approval / Appeal':'approvals or appeals','Tax incentive':'tax incentives','MDC Resolution':'commission resolutions','Development Plan':'development plans','Other':'other filings'};
const PERMIT_COLOR = {'House and duplex permits':'#D9731A','Multifamily permits':'#00856A','Commercial permits':'#8E44AD','Demolition permits':'#232320'};
const VERDICT = {P:'Allowed',S:'Needs a hearing',V:'Only in a long-vacant building',A:'Only as a sideline to another use',N:'Needs a rezoning',U:'Not in the 2026 table'};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const $=id=>document.getElementById(id);
const fmt=n=>Math.round(n).toLocaleString('en-US');
const norm=v=>String(v||'').toUpperCase().replace(/\s+/g,'');
const title=s=>String(s||'').toLowerCase().replace(/\b([a-z])/g,(m,c)=>c.toUpperCase()).replace(/\b(Ne|Nw|Se|Sw)\b/g,m=>m.toUpperCase());
const prettyAddr=s=>title(s).replace(/,\s*In\b/,', IN').replace(/, IN,\s*(\d{5})/,', IN $1');
const longDate=d=>new Date(d+'T12:00:00').toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'});
let LOTS=null, CTX=null, OUTLINE=null;

/* ---- geometry and geocoding, shared with the parking map ---- */
@@GEOM@@

function say(t){const s=$('status'); s.textContent=t; s.hidden=!t;}
async function getJSON(u){const r=await fetch(u); if(!r.ok) throw new Error(u+' '+r.status); return r.json();}
function gisAt(layer,lat,lng,fields){
  return getJSON(CFG.gis+layer+'/query?geometry='+lng+','+lat+'&geometryType=esriGeometryPoint&inSR=4326&spatialRel=esriSpatialRelIntersects'
    +'&outFields='+(fields||'*')+'&returnGeometry=false&f=json').then(j=>(j.features||[]).map(f=>f.attributes));
}
/* same forgiving match the build map uses: exact, hyphen-blind, then prefix */
function classify(raw,use,M){
  let v=norm(raw); const tr=M.gis_translate||{}; if(tr[v]) v=norm(tr[v]);
  for(const pfx of Object.keys(M.special_prefixes||{})) if(v.startsWith(norm(pfx))) return 'X';
  const hit=list=>(list||[]).some(d=>{const n=norm(d); return v===n||v.replace(/-/g,'')===n.replace(/-/g,'')||v.startsWith(n);});
  if(hit(use.P)) return 'P'; if(hit(use.S)) return 'S'; if(hit(use.V)) return 'V'; if(hit(use.A)) return 'A';
  return hit(M.districts_known)?'N':'U';
}

async function build(lat,lng,label){
  $('ask').hidden=true; say('Building the report for this mile\u2026');
  const at='at='+lat.toFixed(5)+','+lng.toFixed(5)+(label?'&label='+encodeURIComponent(label):'');
  const today=new Date(), iso=d=>d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
  const todayS=iso(today), yearAgo=iso(new Date(today.getFullYear()-1,today.getMonth(),today.getDate()));

  let filings, lots, ctx, matrix, dinfo, SC, permits;
  try{
    [filings,lots,ctx,matrix,dinfo,SC,permits]=await Promise.all([getJSON('data/filings.geojson'),getJSON('data/parking_lots.json'),
      getJSON('data/parking_context.json'),getJSON('data/use_matrix.json'),getJSON('data/district_info.json').catch(()=>({districts:{}})),
      getJSON('data/parking_score.json').then(decodeScore).catch(()=>null),getJSON('data/permits.geojson').catch(()=>null)]);
  }catch(err){ say('Could not load the data for this report ('+err.message+'). Try again in a moment.'); return; }
  CTX=ctx; OUTLINE=decodeRing(ctx.outline,ctx.q);
  if(!pointInRing(lng,lat,OUTLINE)){ $('ask').hidden=false; say('That spot is outside Marion County, where our records stop.'); return; }
  LOTS=lots.lots.map(l=>{
    const rings=[]; for(let i=1;i<l.length;i++) rings.push(decodeRing(l[i],lots.q));
    let w=Infinity,s=Infinity,e=-Infinity,n=-Infinity; const o=rings[0];
    for(let i=0;i<o.length;i+=2){ if(o[i]<w)w=o[i]; if(o[i]>e)e=o[i]; if(o[i+1]<s)s=o[i+1]; if(o[i+1]>n)n=o[i+1]; }
    return {sqft:l[0],rings,w,s,e,n,ll:null};
  });

  /* ---------- head ---------- */
  $('alertCell').value=Math.floor(lat*100)+'_'+Math.floor(lng*100);
  $('rLabel').textContent=label?prettyAddr(label):('The mile around '+lat.toFixed(4)+', '+lng.toFixed(4));
  $('rSub').textContent='Everything IndyIMBY tracks within one mile of this spot. Prepared '+today.toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric'})
    +(filings.updated?', from city records through '+longDate(String(filings.updated).slice(0,10))+'.':'.');
  document.title=(label?prettyAddr(label.split(',')[0]):'Your mile')+': mile report \u2014 IndyIMBY';

  /* ---------- parking ---------- */
  const m=measure(lat,lng), c=ctx.county, stalls=roundStalls(m.stalls);
  const sc=m.nLots>0?scoreAt(SC,lat,lng):null; if(sc) m.rank=sc.score;      // same grid as the homepage and the parking map
  $('kScore').hidden=$('rWhy').hidden=!sc;
  if(sc){ $('kScoreN').textContent=sc.score; $('kScoreN').style.color=sc.color; $('kScoreBand').textContent=sc.band; }
  $('gPark').textContent=m.share.toFixed(1)+'%';
  $('kLede').innerHTML='<b>'+m.share.toFixed(1)+'%</b> of the land within a mile is surface parking lot, against '+c.parking_share_pct.toFixed(1)+'% for Marion County as a whole. '
    +(m.nLots===0?'':(m.rank>=50?'That is more than the mile around <b>'+m.rank+'%</b> of county residents.':'That is less than the mile around <b>'+(100-m.rank)+'%</b> of county residents.'));
  $('kTiles').innerHTML='<div><b>'+(m.acres<10?m.acres.toFixed(1):fmt(m.acres))+' acres</b><span>of surface lot, in '+fmt(m.nLots)+' lots</span></div>'
    +'<div><b>'+(stalls?'about ':'')+fmt(stalls)+'</b><span>parking stalls, estimated</span></div>'
    +'<div><b>'+fmt(m.people)+'</b><span>residents, 2020 Census'+(m.people>0&&stalls>0?' // '+(stalls/m.people).toFixed(1)+' stalls each':'')+'</span></div>';
  $('kMore').innerHTML='<a href="/parking?'+at+'">Open this mile on the parking map &rarr;</a>';

  /* ---------- proposals ---------- */
  const near=[];
  for(const f of filings.features||[]){
    const g=f.geometry&&f.geometry.coordinates; if(!g) continue;
    const x=(g[0]-lng)*m.g.kx, y=(g[1]-lat)*m.g.ky, d=Math.sqrt(x*x+y*y);
    if(d<=ctx.radius_m) near.push({p:f.properties,ll:[g[1],g[0]],mi:d/1609.344,when:f.properties.meeting_date||''});
  }
  /* a case continued across several hearings is still one proposal: keep its next hearing if one is ahead, else its latest */
  const byCase={};
  near.forEach((n,i)=>{
    const k=n.p.case||('#'+i), cur=byCase[k];
    if(!cur){ byCase[k]=n; n.times=1; return; }
    const better=(n.when>=todayS)?(cur.when<todayS||n.when<cur.when):(cur.when<todayS&&n.when>cur.when);
    if(better){ n.times=cur.times+1; byCase[k]=n; } else cur.times++;
  });
  const cases=Object.values(byCase);
  const upcoming=cases.filter(n=>n.when>=todayS).sort((a,b)=>a.when<b.when?-1:a.when>b.when?1:a.mi-b.mi);
  const recent=cases.filter(n=>n.when<todayS&&n.when>=yearAgo).sort((a,b)=>a.when>b.when?-1:a.when<b.when?1:a.mi-b.mi);
  const year=upcoming.concat(recent);
  const item=n=>{
    const p=n.p, zc=(p.zoning_from&&p.zoning_to)?('Rezone from '+esc(p.zoning_from)+' to '+esc(p.zoning_to)):esc(TYPE_PLAIN[p.type]||p.type||'Filing');
    return '<li><span class="dot" style="background:'+(TYPE_COLOR[p.type]||TYPE_COLOR.Other)+'"></span>'
      +'<div class="p-what">'+zc+(p.address?' at '+esc(title(p.address)):'')+'</div>'
      +'<div class="p-when">'+(n.when?longDate(n.when):'date not set')+'</div>'
      +'<div class="p-meta">'+esc(p.case||'')+' // '+esc(p.board||'')+(n.times>1?' // on '+n.times+' agendas':'')+' // '+(n.mi<.095?'next door':n.mi.toFixed(1)+' mi away')
      +(p.agenda_url?' // <a href="'+esc(p.agenda_url)+'" target="_blank" rel="noopener">agenda</a>':'')
      +(p.case?' // <a href="/?case='+encodeURIComponent(p.case)+'">on the map</a>':'')+'</div></li>';
  };
  $('gCount').textContent=fmt(year.length);
  if(upcoming.length){ $('gNext').textContent=new Date(upcoming[0].when+'T12:00:00').toLocaleDateString('en-US',{month:'short',day:'numeric'}); }
  else{ $('gNext').textContent='None'; $('gNextL').textContent='hearings scheduled nearby right now'; }
  const counts={}; year.forEach(n=>{counts[n.p.type]=(counts[n.p.type]||0)+1});
  const parts=Object.keys(counts).sort((a,b)=>counts[b]-counts[a]).slice(0,4).map(t=>counts[t]+' '+(counts[t]===1?(TYPE_PLAIN[t]||t).toLowerCase():(TYPE_PLURAL[t]||((TYPE_PLAIN[t]||t).toLowerCase()+'s'))));
  $('pLede').innerHTML=year.length
    ?'<b>'+fmt(year.length)+(year.length===1?' proposal':' proposals')+'</b> within a mile reached a city hearing agenda in the past 12 months'+(parts.length?': '+esc(parts.join(', '))+'.':'.')
    :'Nothing within a mile has reached a city hearing agenda in the past 12 months.';
  $('pUpcoming').innerHTML=upcoming.length?upcoming.map(item).join(''):'<li class="empty" style="display:block">No hearings are scheduled within a mile right now. Agendas are checked every Monday, Wednesday and Friday.</li>';
  const SHOW=12;
  $('pRecent').innerHTML=recent.length?recent.slice(0,SHOW).map(item).join(''):'<li class="empty" style="display:block">None.</li>';
  $('pMore').innerHTML=(recent.length>SHOW?'And '+(recent.length-SHOW)+' more. ':'')+'<a href="/?'+at+'">See every proposal in this mile on the map &rarr;</a>'
    +(cases.length>year.length?' The map also holds '+(cases.length-year.length)+(cases.length-year.length===1?' older one.':' older ones.'):'');

  /* ---------- building permits: one entry per address and permit type ---------- */
  const built=[];
  for(const f of (permits&&permits.features)||[]){
    const g=f.geometry.coordinates, x=(g[0]-lng)*m.g.kx, y=(g[1]-lat)*m.g.ky, d=Math.sqrt(x*x+y*y);
    if(d<=ctx.radius_m&&f.properties.meeting_date>=yearAgo) built.push({p:f.properties,ll:[g[1],g[0]],mi:d/1609.344,when:f.properties.meeting_date});
  }
  built.sort((a,b)=>a.when>b.when?-1:a.when<b.when?1:a.mi-b.mi);
  const places=list=>new Set(list.map(b=>b.p.address)).size, kind=t=>t.replace(' permits','').toLowerCase();
  const STAGES=['Issued','Ready to issue','In review','Closed'];
  const permitItem=b=>{
    const p=b.p, st=STAGES.filter(k=>p.stages[k]).map(k=>(p.count>1?p.stages[k]+' ':'')+k.toLowerCase()).join(', ');
    return '<li><span class="dot" style="background:'+(PERMIT_COLOR[p.type]||'#6B7280')+'"></span>'
      +'<div class="p-what">'+esc(p.type.replace(' permits',''))+(p.count===1?' permit':' permits')+' at '+esc(title(p.address))+'</div>'
      +'<div class="p-when">'+longDate(b.when)+'</div>'
      +'<div class="p-meta">'+(p.count>1?p.count+' permits: '+st:esc(p.permits[0][1])+' // '+st)+' // '+(b.mi<.015?'right here':b.mi<.095?'next door':b.mi.toFixed(1)+' mi away')
      +(p.reads==='new'?' // <b>likely a new building</b>':p.reads==='existing'?' // likely work on an existing building':'')
      +(p.cases.length?(p.cases.length===1?' // same address as case ':' // same address as cases ')+p.cases.map(c=>'<a href="/?case='+encodeURIComponent(c[0])+'">'+esc(c[0])+'</a>').join(', '):'')+'</div></li>';
  };
  if(!permits){
    $('gPermits').textContent='n/a'; $('bLede').textContent='The permit records did not load just now. Try again in a moment.';
  }else{
    const since=permits.from&&permits.from>yearAgo?permits.from:yearAgo, sinceS=new Date(since+'T12:00:00').toLocaleDateString('en-US',{month:'long',year:'numeric'});
    const n=places(built), issued=places(built.filter(b=>b.p.stages.Issued)), fresh=places(built.filter(b=>b.p.reads==='new')), old=places(built.filter(b=>b.p.reads==='existing')), gone=places(built.filter(b=>b.p.reads==='demolition')), linked=built.filter(b=>b.p.cases.length), rest=built.filter(b=>!b.p.cases.length);
    const kinds=Object.keys(PERMIT_COLOR).map(t=>[t,built.filter(b=>b.p.type===t).length]).filter(k=>k[1]).sort((a,b)=>b[1]-a[1]).map(k=>k[1]+' '+kind(k[0]));
    $('gPermits').textContent=fmt(n); $('gPermitsL').textContent=(n===1?'address':'addresses')+' with building permits since '+sinceS;
    $('bLede').innerHTML=n
      ?'<b>'+fmt(n)+(n===1?' address':' addresses')+'</b> within a mile '+(n===1?'has':'have')+' a building permit on file since '+sinceS+': '+esc(kinds.join(', '))+'. '
        +(issued?'<b>'+fmt(issued)+'</b> '+(issued===1?'has':'have')+' at least one permit issued and still open. ':'')
        +(fresh?'<b>'+fmt(fresh)+'</b> '+(fresh===1?'looks':'look')+' like new construction, on lots the city lists as vacant':'None look like new construction on a vacant lot')+(old?', and <b>'+fmt(old)+'</b> like work on existing buildings':'')+(gone?', and <b>'+fmt(gone)+'</b> '+(gone===1?'is a demolition':'are demolitions'):'')+'. City records don\u2019t settle the rest.'
      :'No building permits are on file within a mile since '+sinceS+' among the types we track.';
    const SHOWP=10;
    $('bLinkedH').hidden=!linked.length; $('bLinked').innerHTML=linked.slice(0,SHOWP).map(permitItem).join('');
    $('bRecentH').hidden=!rest.length; $('bRecentH').textContent=linked.length?'Other recent building permits':'Latest building permits';
    $('bRecent').innerHTML=rest.slice(0,SHOWP).map(permitItem).join('');
    const left=Math.max(0,linked.length-SHOWP)+Math.max(0,rest.length-SHOWP);
    $('bMore').innerHTML=n?(left?'And '+left+' more. ':'')+'<a href="/?show=permits&'+at+'">See every permit in this mile on the map &rarr;</a>':'';
  }

  /* ---------- map ---------- */
  const map=L.map('rmap',{scrollWheelZoom:false,zoomSnap:.25});
  const tiles=protomapsL.leafletLayer({...CFG.basemap,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> // <a href="https://protomaps.com">Protomaps</a> // lots: IndyGIS'}).addTo(map);
  const dots=[];
  const circ=[]; for(let i=0;i<CFG.nseg;i++) circ.push([lat+m.C.cy[i]/m.g.ky,lng+m.C.cx[i]/m.g.kx]);
  L.polygon(m.shapes,{renderer:L.canvas({padding:.3}),stroke:false,fillColor:'#E9695F',fillOpacity:.5,interactive:false}).addTo(map);
  L.polygon([[[85,-180],[85,180],[-85,180],[-85,-180]],circ],{stroke:false,fillColor:'#FBFBF8',fillOpacity:.6,smoothFactor:0,interactive:false}).addTo(map);
  L.polygon(circ,{color:'#232320',weight:1.6,fill:false,smoothFactor:0,interactive:false}).addTo(map);
  built.slice().reverse().forEach(b=>{                       // small and underneath: proposals stay the main thing on this map
    const color=PERMIT_COLOR[b.p.type]||'#6B7280'; dots.push({ll:b.ll,color,r:3.5,w:1,line:'#fff'});
    L.circleMarker(b.ll,{radius:3.5,weight:1,color:'#fff',fillColor:color,fillOpacity:.95})
      .bindPopup('<b>'+esc(b.p.type)+'</b><br>'+esc(title(b.p.address))+'<br>'+b.p.count+(b.p.count===1?' permit':' permits')+' // latest '+longDate(b.when)).addTo(map);
  });
  recent.slice().reverse().concat(upcoming).forEach(n=>{
    const up=n.when>=todayS; dots.push({ll:n.ll,r:up?8:6,w:up?2:1.2,line:up?'#232320':'#fff',color:TYPE_COLOR[n.p.type]||TYPE_COLOR.Other});
    L.circleMarker(n.ll,{radius:up?8:6,weight:up?2:1.2,color:up?'#232320':'#fff',fillColor:TYPE_COLOR[n.p.type]||TYPE_COLOR.Other,fillOpacity:.95})
      .bindPopup('<b>'+esc(TYPE_PLAIN[n.p.type]||n.p.type)+'</b><br>'+esc(title(n.p.address||''))+'<br>'+esc(n.p.case||'')+(n.when?' // '+longDate(n.when):'')).addTo(map);
  });
  L.circleMarker([lat,lng],{radius:7,weight:2,color:'#232320',fillColor:'#FAD980',fillOpacity:1,interactive:false}).addTo(map);
  const types=Object.keys(counts).sort((a,b)=>counts[b]-counts[a]).slice(0,5);
  $('legend').innerHTML=types.map(t=>'<span><i style="background:'+(TYPE_COLOR[t]||TYPE_COLOR.Other)+'"></i>'+esc(TYPE_PLAIN[t]||t)+'</span>').join('')
    +Object.keys(PERMIT_COLOR).filter(t=>built.some(b=>b.p.type===t)).map(t=>'<span><i style="width:8px;height:8px;background:'+PERMIT_COLOR[t]+'"></i>'+esc(t.replace(/s$/,''))+'</span>').join('')
    +'<span><i class="sq" style="background:rgba(233,105,95,.6)"></i>Surface parking lot</span><span><i style="background:#FAD980;border:2px solid #232320"></i>This address</span>';

  $('report').hidden=false; say('');
  /* arriving from an alerts link: bring the sign-up box into view once the page has settled */
  if(location.hash==='#alertForm') setTimeout(()=>{ $('alertForm').scrollIntoView({block:'center'}); try{$('alertEmail').focus({preventScroll:true})}catch(e){} },1500);
  map.fitBounds(L.latLngBounds(circ),{padding:[14,14]});
  /* Take one still of the map as first framed; the printed report uses it in place of the live map. */
  let snapped=false;
  const snapshot=()=>{
    if(snapped) return; snapped=true;
    try{
      const el=$('rmap'), W=el.clientWidth, H=el.clientHeight, k=2, cv=document.createElement('canvas'); cv.width=W*k; cv.height=H*k;
      const c2=cv.getContext('2d'); c2.scale(k,k); c2.fillStyle='#EFEEE8'; c2.fillRect(0,0,W,H);
      const hr=el.getBoundingClientRect();
      el.querySelectorAll('canvas.leaflet-tile').forEach(t=>{const r=t.getBoundingClientRect();
        if(r.width&&t.width) c2.drawImage(t,Math.floor(r.left-hr.left),Math.floor(r.top-hr.top),Math.ceil(r.width)+1,Math.ceil(r.height)+1);});
      const P=ll=>map.latLngToContainerPoint(ll), trace=ring=>{for(let i=0;i<ring.length;i++){const q=P(ring[i]); if(i) c2.lineTo(q.x,q.y); else c2.moveTo(q.x,q.y);} c2.closePath();};
      c2.fillStyle='rgba(233,105,95,.5)'; for(const shape of m.shapes){c2.beginPath(); shape.forEach(trace); c2.fill('evenodd');}
      c2.beginPath(); c2.rect(0,0,W,H); trace(circ); c2.fillStyle='rgba(251,251,248,.6)'; c2.fill('evenodd');
      c2.beginPath(); trace(circ); c2.lineWidth=1.6; c2.strokeStyle='#232320'; c2.stroke();
      dots.forEach(d=>{const q=P(d.ll); c2.beginPath(); c2.arc(q.x,q.y,d.r,0,2*Math.PI); c2.fillStyle=d.color; c2.fill(); c2.lineWidth=d.w; c2.strokeStyle=d.line; c2.stroke();});
      const h=P([lat,lng]); c2.beginPath(); c2.arc(h.x,h.y,7,0,2*Math.PI); c2.fillStyle='#FAD980'; c2.fill(); c2.lineWidth=2; c2.strokeStyle='#232320'; c2.stroke();
      c2.font='11px Jost, sans-serif'; const cr='\u00A9 OpenStreetMap // lots: IndyGIS', cw=c2.measureText(cr).width;
      c2.fillStyle='rgba(251,251,248,.85)'; c2.fillRect(W-cw-14,H-20,cw+14,20); c2.fillStyle='#6E6E68'; c2.fillText(cr,W-cw-7,H-6);
      $('rmapPrint').src=cv.toDataURL('image/png'); document.body.classList.add('snap');
    }catch(e){ snapped=false; }
  };
  tiles.on('load',()=>setTimeout(snapshot,500));
  setTimeout(snapshot,7000);

  $('fine').innerHTML='<b>What this is.</b> A summary drawn from public records, not a zoning determination or legal advice; check with the Department of Metropolitan Development before relying on it. '
    +'Proposals are those on city hearing agendas since mid-2025 (Metropolitan Development Commission, Hearing Examiner, Boards of Zoning Appeals, Plat Committee, IHPC); locations are approximate. '
    +(permits&&permits.through?'Building permits are from the city\u2019s Accela records through '+longDate(permits.through)+', leaving out cancelled ones; an issued permit means work is allowed, not that it has started. ':'')
    +'Zoning, council district, township and neighborhood come live from the City&rsquo;s GIS. Parking is the IndyGIS surface-lot layer, which leaves out garages, driveways, street parking and most apartment lots; stalls are estimated at one per 330 square feet, as in the Proformus study '
    +'<a href="https://docs.proformus.com/parking-study/">Required Parking in Indianapolis</a>. Residents are 2020 Census blocks. '
    +'<span class="no-print">Planning something on this lot? <a href="/build?'+at+'">Check a use, or ask Proformus about the site</a>.</span> '
    +'IndyIMBY // indyimby.com';

  /* ---------- the lot, and who decides: four look-ups against the City's GIS ---------- */
  gisAt(CFG.zoning,lat,lng,'LABEL').then(a=>{
    const z=a[0]&&a[0].LABEL;
    if(!z){ $('gZone').textContent='n/a'; $('lLede').textContent='The City\u2019s map shows no zoning district at this exact point; it may fall on a street or right-of-way.'; return; }
    const key=Object.keys(dinfo.districts||{}).find(k=>norm(k).replace(/-/g,'')===norm(z).replace(/-/g,'')), info=key?dinfo.districts[key]:null;
    $('gZone').textContent=key||z;
    const special=Object.keys(matrix.special_prefixes||{}).find(pfx=>norm(z).startsWith(norm(pfx)));
    if(special){
      $('lLede').innerHTML='This lot is zoned <b>'+esc(z)+'</b>. '+esc(matrix.special_prefixes[special])+'. What is allowed here depends on that district\u2019s own approvals, not the general use table.';
    }else{
      $('lLede').innerHTML='This lot is zoned <b>'+esc(key||z)+'</b>'+(info?', '+esc(info.name)+': '+esc(String(info.summary||'').replace(/\.$/,''))+'.':'.')
        +' Under the use table in effect since March 2026, here is how the uses people ask about most come out:';
      $('lUses').innerHTML=CFG.uses.map(id=>matrix.uses.find(u=>u.id===id)).filter(Boolean).map(u=>{
        const v=classify(z,u,matrix), acc=(v==='A'&&u.acc);      // an ADU is an accessory use by nature: 'A' means yes
        return '<tr><td>'+esc(u.label)+'</td><td class="v-'+(acc?'P':v)+'">'+(acc?'Allowed, alongside a main use':VERDICT[v])+'</td></tr>';
      }).join('');
    }
    $('lMore').innerHTML='<a href="/build?'+at+'">Check any other use on this lot &rarr;</a>';
  }).catch(()=>{ $('gZone').textContent='n/a'; $('lLede').textContent='The City\u2019s zoning map did not answer just now. Try the build map for this lot instead.'; $('lMore').innerHTML='<a href="/build?'+at+'">Open the build map &rarr;</a>'; });

  const who=[], draw=()=>{ $('wList').innerHTML=who.sort((a,b)=>a[0]-b[0]).map(w=>'<div><span>'+w[1]+'</span><span>'+w[2]+'</span></div>').join(''); };
  gisAt(CFG.council,lat,lng,'COUNCIL').then(a=>{ if(a[0]&&a[0].COUNCIL){ who.push([1,'Council district','City-County Council District '+esc(String(+a[0].COUNCIL||a[0].COUNCIL))]); draw(); } }).catch(()=>{});
  gisAt(CFG.township,lat,lng,'TOWNSHIP').then(a=>{ if(a[0]&&a[0].TOWNSHIP){ who.push([2,'Township',esc(title(a[0].TOWNSHIP))+' Township']); draw(); } }).catch(()=>{});
  gisAt(CFG.hood,lat,lng,'NAME').then(a=>{ if(a[0]&&a[0].NAME){ who.push([3,'Neighborhood',esc(a[0].NAME)]); draw(); } }).catch(()=>{});
  Promise.all([gisAt(CFG.orgs,lat,lng,'ORG_NAME,ORG_TYPE,URL,NORTH,STATUS,TOWNSHIP1,TOWNSHIP2,TOWNSHIP3,TOWNSHIP4,TOWNSHIP5,TOWNSHIP6,TOWNSHIP7,TOWNSHIP8,TOWNSHIP9'),getJSON('data/org_links.json').then(j=>j.links||{}).catch(()=>({}))]).then(([a,LINKS])=>{
    /* registered neighborhood associations only, by name and website: the registry also lists officers, which we leave out */
    const span=o=>[1,2,3,4,5,6,7,8,9].filter(i=>String(o['TOWNSHIP'+i]||'').trim()).length;   // countywide umbrella groups span many townships
    /* the registry's web addresses are often dead or resold: link only those scraper/org_links.py found working */
    const linkOf=o=>LINKS[String(o.ORG_NAME).trim()]||'', named=o=>{const u=linkOf(o), name=esc(String(o.ORG_NAME).trim().replace('Englewoood','Englewood'));
      return /^https?:\/\/[^\s"<>]+$/i.test(u)?'<a href="'+esc(u)+'" target="_blank" rel="noopener">'+name+'</a>':name;};
    const isCDC=o=>/development corp|\bCDC\b|Southeast Neighborhood Development|Irvington Development Org/i.test(o.ORG_NAME||'');
    const cdcs=a.filter(o=>isCDC(o)&&linkOf(o)&&span(o)<=4&&!/^varies$/i.test(o.NORTH||'')&&!/^i/i.test(o.STATUS||''));
    const cdcList=[...new Set(cdcs.map(named))].slice(0,4);
    if(cdcList.length){ who.push([5,cdcList.length===1?'Community development corporation':'Community development corporations',cdcList.join('<br>')]); draw(); }
    let local=a.filter(o=>o.ORG_TYPE==='N'&&o.ORG_NAME&&!isCDC(o)&&!/^varies$/i.test(o.NORTH||'')&&!/^i/i.test(o.STATUS||''));
    const least=Math.max(1,Math.min.apply(null,local.map(span))); local=local.filter(o=>span(o)<=least);   // keep the most local ones
    const seen={}, list=local.filter(o=>!seen[o.ORG_NAME]&&(seen[o.ORG_NAME]=1)).slice(0,6).map(named);
    if(list.length){ who.push([4,'Neighborhood groups registered with the city',list.join('<br>')]); draw(); }
  }).catch(()=>{});
}

/* ---------- buttons ---------- */
$('printBtn').addEventListener('click',()=>window.print());
$('copyBtn').addEventListener('click',()=>{
  const u=location.href, ok=()=>{$('copyBtn').textContent='Link copied'};
  if(navigator.clipboard&&navigator.clipboard.writeText) navigator.clipboard.writeText(u).then(ok,()=>prompt('Copy this link:',u)); else prompt('Copy this link:',u);
});
$('askForm').addEventListener('submit',async e=>{
  e.preventDefault(); const q=$('askAddr').value.trim(); if(!q) return;
  $('askHint').textContent='Finding that address\u2026';
  const hit=await findAddress(q);
  if(!hit){ $('askHint').textContent='Couldn\u2019t find that address. Try adding the street type (St, Ave, Dr).'; return; }
  location.href='/report?at='+hit.lat.toFixed(5)+','+hit.lng.toFixed(5)+'&label='+encodeURIComponent(hit.label);
});

/* ---------- start ---------- */
(function(){
  const p=new URLSearchParams(location.search), at=p.get('at');
  if(at){
    const [la,ln]=at.split(',').map(Number);
    if(isFinite(la)&&isFinite(ln)){ build(la,ln,(p.get('label')||'').slice(0,120)); return; }
  }
  $('ask').hidden=false;
})();
</script>
@@MENU_JS@@
</body>
</html>
'''
out = T.replace('@@HEADER_CSS@@', HEADER_CSS).replace('@@NAV@@', NAV).replace('@@GEOM@@', GEOM).replace('@@MENU_JS@@', MENU_JS)
assert '@@' not in out
open(OUT, 'w', encoding='utf-8', newline='').write(out)
print('wrote', OUT, len(out), 'bytes')
