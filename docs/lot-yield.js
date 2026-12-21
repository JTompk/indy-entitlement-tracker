/* lot-yield.js — the lot study behind map.indyimby.com/build
   ------------------------------------------------------------------
   Given one parcel, its neighbours, the zoning around it and the street
   centrelines, work out:
     1. which lot lines are front, side, rear, alley or corner;
     2. the yard each line owes under its zoning district;
     3. the as-of-right envelope, floor by floor;
     4. how much building, and how many homes, fit inside it — once under
        zoning alone, once with the required parking laid out on the surface.
   Every number the page prints carries the table or section it came from.
   Standards live in data/dimensional.json; nothing here is a dimension.
   No DOM, no Leaflet: runs in the browser and in Node (tests).           */
(function (root) {
  'use strict';

  /* ---------- geometry (local plane, US feet) ---------- */
  const M2FT = 3.280839895;
  function ftPerDeg(lat) {
    const p = lat * Math.PI / 180;
    return {
      lat: (111132.92 - 559.82 * Math.cos(2 * p) + 1.175 * Math.cos(4 * p)) * M2FT,
      lng: (111412.84 * Math.cos(p) - 93.5 * Math.cos(3 * p) + 0.118 * Math.cos(5 * p)) * M2FT
    };
  }
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
  const add = (a, b) => [a[0] + b[0], a[1] + b[1]];
  const mul = (a, k) => [a[0] * k, a[1] * k];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1];
  const len = a => Math.hypot(a[0], a[1]);
  const unit = a => { const l = len(a) || 1; return [a[0] / l, a[1] / l]; };

  function signedArea(r) {
    let s = 0;
    for (let i = 0, n = r.length; i < n; i++) { const a = r[i], b = r[(i + 1) % n]; s += a[0] * b[1] - b[0] * a[1]; }
    return s / 2;
  }
  const area = r => Math.abs(signedArea(r));
  function inRing(p, r) {
    let c = false;
    for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
      const a = r[i], b = r[j];
      if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]) c = !c;
    }
    return c;
  }
  /* polys: [{outer:[..], holes:[[..]]}] */
  const inPoly = (p, poly) => inRing(p, poly.outer) && !(poly.holes || []).some(h => inRing(p, h));
  function distSeg(p, a, b) {
    const ab = sub(b, a), t = Math.max(0, Math.min(1, dot(sub(p, a), ab) / (dot(ab, ab) || 1)));
    return len(sub(p, add(a, mul(ab, t))));
  }
  function hull(pts) {
    const p = pts.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    const lo = [], up = [];
    for (const q of p) { while (lo.length >= 2 && cross(lo[lo.length - 2], lo[lo.length - 1], q) <= 0) lo.pop(); lo.push(q); }
    for (let i = p.length - 1; i >= 0; i--) { const q = p[i]; while (up.length >= 2 && cross(up[up.length - 2], up[up.length - 1], q) <= 0) up.pop(); up.push(q); }
    lo.pop(); up.pop(); return lo.concat(up);
  }
  /* keep the part of ring r where (p - p0)·n >= d  (Sutherland–Hodgman, one half-plane) */
  function clip(r, p0, n, d) {
    const out = [], f = p => dot(sub(p, p0), n) - d;
    for (let i = 0; i < r.length; i++) {
      const a = r[i], b = r[(i + 1) % r.length], fa = f(a), fb = f(b);
      if (fa >= 0) out.push(a);
      if ((fa >= 0) !== (fb >= 0)) { const t = fa / (fa - fb); out.push(add(a, mul(sub(b, a), t))); }
    }
    return out;
  }
  function tidy(r) {              /* drop duplicate and collinear vertices */
    let o = [];
    for (const p of r) if (!o.length || len(sub(p, o[o.length - 1])) > 0.4) o.push(p);
    if (o.length > 1 && len(sub(o[0], o[o.length - 1])) <= 0.4) o.pop();
    let changed = true;
    while (changed && o.length > 3) {
      changed = false;
      for (let i = 0; i < o.length; i++) {
        const a = o[(i + o.length - 1) % o.length], b = o[i], c = o[(i + 1) % o.length];
        const u = unit(sub(b, a)), v = unit(sub(c, b));
        if (Math.abs(u[0] * v[1] - u[1] * v[0]) < 0.035 && dot(u, v) > 0) { o.splice(i, 1); changed = true; break; }   /* < 2 degrees */
      }
    }
    return o;
  }

  /* ---------- GeoJSON in ---------- */
  function ringsOf(geom) {       /* -> [{outer, holes}] in lng/lat */
    if (!geom) return [];
    const polys = geom.type === 'Polygon' ? [geom.coordinates] : geom.type === 'MultiPolygon' ? geom.coordinates : [];
    return polys.map(p => ({ outer: p[0], holes: p.slice(1) }));
  }
  function linesOf(geom) {
    if (!geom) return [];
    return geom.type === 'LineString' ? [geom.coordinates] : geom.type === 'MultiLineString' ? geom.coordinates : [];
  }

  const STREET_CLASS = t => {
    t = String(t || '').toUpperCase();
    if (/FREEWAY|EXPRESSWAY/.test(t)) return 'expressway';
    if (/ARTERIAL/.test(t)) return 'thoroughfare';
    if (/COLLECTOR/.test(t)) return 'collector';
    return 'local';
  };
  const CLASS_WORD = { expressway: 'expressway', thoroughfare: 'primary or secondary thoroughfare', collector: 'collector street', local: 'local street' };
  const normKey = v => String(v || '').toUpperCase().replace(/[\s-]+/g, '');
  const normStreet = v => String(v || '').toUpperCase().replace(/[^A-Z0-9 ]/g, '').replace(/\s+/g, ' ').trim();

  /* ---------- 1. read the lot ---------- */
  function analyzeLot(inp) {
    const polys = ringsOf(inp.parcel.geometry);
    if (!polys.length) return null;
    let main = polys[0];
    for (const p of polys) if (p.outer.length > main.outer.length) main = p;
    const o = main.outer[0], k = ftPerDeg(o[1]);
    const toFt = c => [(c[0] - o[0]) * k.lng, (c[1] - o[1]) * k.lat];
    const toLL = p => [p[0] / k.lng + o[0], p[1] / k.lat + o[1]];
    const L = g => ({ outer: g.outer.map(toFt), holes: (g.holes || []).map(h => h.map(toFt)) });

    let ring = tidy(main.outer.map(toFt));
    if (ring.length < 3) return null;
    if (signedArea(ring) < 0) ring.reverse();                    /* counter-clockwise */
    const A = area(ring), H = hull(ring), cen = centroid(ring);

    const myId = (inp.parcel.properties || {}).PARCEL_C;
    const nbrs = [];
    (inp.neighbors || []).forEach(f => {
      const pr = f.properties || {};
      if (myId != null && pr.PARCEL_C === myId) return;
      /* a record that covers this lot's own centre is the same land filed twice, or a parent tract: not a neighbour */
      ringsOf(f.geometry).forEach(g => { const lp = L(g); if (!inPoly(cen, lp)) nbrs.push({ poly: lp, props: pr }); });
    });
    const zones = [];
    (inp.zoning || []).forEach(f => ringsOf(f.geometry).forEach(g => zones.push({ poly: L(g), label: (f.properties || {}).LABEL })));
    const streets = [];
    (inp.streets || []).forEach(f => linesOf(f.geometry).forEach(l => streets.push({
      pts: l.map(toFt), name: (f.properties || {}).FULL_STNAME, cls: STREET_CLASS((f.properties || {}).T_FARE), row: +(f.properties || {}).PROP_ROW || null
    })));

    const zoneAt = p => { const z = zones.find(z => inPoly(p, z.poly)); return z ? z.label : null; };
    const nbrAt = p => nbrs.find(n => inPoly(p, n.poly)) || null;

    const edges = ring.map((a, i) => {
      const b = ring[(i + 1) % ring.length], d = sub(b, a), l = len(d), t = unit(d), n = [t[1], -t[0]];   /* outward for CCW */
      const mid = add(a, mul(d, 0.5)), e = { i, a, b, len: l, t, n, mid };
      const probeOut = add(mid, mul(n, 1));
      e.onHull = !inRing(probeOut, H) || distToRing(mid, H) < 0.6;
      /* what is on the other side: a lot, an alley, or a street */
      const samples = l > 24 ? [0.25, 0.5, 0.75] : [0.5];
      let lot = 0, alley = 0, across = null, nbr = null;
      samples.forEach(s => {
        const base = add(a, mul(d, s));
        let hit = nbrAt(add(base, mul(n, 5)));
        if (hit) { lot++; nbr = nbr || hit; across = across || zoneAt(add(base, mul(n, 5))); return; }
        for (const off of [12, 18, 24, 30]) { hit = nbrAt(add(base, mul(n, off))); if (hit) { alley++; nbr = nbr || hit; across = across || zoneAt(add(base, mul(n, off + 3))); break; } }
      });
      e.abut = lot * 2 >= samples.length && lot ? 'lot' : (alley * 2 >= samples.length && alley ? 'alley' : (lot ? 'lot' : alley ? 'alley' : 'street'));
      /* some rights-of-way are filed as parcels: if the "neighbour" holds the street's own centreline, this is a street line */
      if (e.abut === 'lot' && nbr && l > 6) {
        let q = null, qd = 120;
        streets.forEach(s => { for (let j = 0; j < s.pts.length - 1; j++) {
          const sa = s.pts[j], sb = s.pts[j + 1], ab = sub(sb, sa);
          if (Math.abs(dot(unit(ab), t)) < 0.6) continue;
          const tt = Math.max(0, Math.min(1, dot(sub(mid, sa), ab) / (dot(ab, ab) || 1))), c = add(sa, mul(ab, tt)), dd = len(sub(mid, c));
          if (dd < qd && dot(sub(c, mid), n) > 0) { qd = dd; q = c; }
        } });
        if (q && inPoly(q, nbr.poly)) e.abut = 'street';
      }
      e.across = e.abut === 'street' ? null : across;
      e.nbrClass = nbr && e.abut !== 'street' ? String(nbr.props.PROPERTY_SUB_CLASS_DESCRIPTION || '') : '';
      if (e.abut === 'street') {
        let best = null;
        streets.forEach(s => {
          for (let j = 0; j < s.pts.length - 1; j++) {
            const dd = distSeg(mid, s.pts[j], s.pts[j + 1]), par = Math.abs(dot(unit(sub(s.pts[j + 1], s.pts[j])), t));
            const score = dd + (par > 0.6 ? 0 : 60);          /* prefer the street running along this line */
            if (dd < 170 && (!best || score < best.score)) best = { score, dist: dd, name: s.name, cls: s.cls, row: s.row };
          }
        });
        e.street = best;
      }
      return e;
    });

    /* front = the street line on the address street; other street lines are corner or through */
    const sEdges = edges.filter(e => e.abut === 'street' && e.len > 6);
    const wants = [inp.addressStreet, (inp.parcel.properties || {}).FULL_STNAME].map(normStreet).filter(Boolean);
    const groups = {};
    sEdges.forEach(e => { const g = e.street && e.street.name ? normStreet(e.street.name) : 'dir' + Math.round(Math.atan2(e.n[1], e.n[0]) / (Math.PI / 4)); (groups[g] = groups[g] || []).push(e); });
    const gk = Object.keys(groups), gl = g => groups[g].reduce((s, e) => s + e.len, 0);
    let primary = null;
    wants.forEach(want => { primary = primary || gk.find(g => g === want) || gk.find(g => g.indexOf('dir') !== 0 && (g.indexOf(want) >= 0 || want.indexOf(g) >= 0)); });
    let frontHow = primary ? 'address' : 'shortest';
    if (!primary && gk.length) primary = gk.slice().sort((x, y) => gl(x) - gl(y))[0];
    let landlocked = false;
    if (!primary) {             /* no street line found: take the line nearest a street */
      landlocked = true;
      let be = null, bd = 1e9;
      edges.forEach(e => streets.forEach(s => { for (let j = 0; j < s.pts.length - 1; j++) { const dd = distSeg(e.mid, s.pts[j], s.pts[j + 1]); if (dd < bd) { bd = dd; be = e; } } }));
      be = be || edges.slice().sort((x, y) => y.len - x.len)[0];
      be.kind = 'front'; groups._ = [be]; primary = '_';
    }
    const fN = unit(groups[primary].reduce((s, e) => add(s, mul(e.n, e.len)), [0, 0]));
    const fT = [-fN[1], fN[0]];
    edges.forEach(e => {
      const c = dot(e.n, fN);
      if (e.abut === 'street' && e.len > 6) {
        const g = e.street && e.street.name ? normStreet(e.street.name) : null;
        if (groups[primary].indexOf(e) >= 0 || c > 0.75) e.kind = 'front';
        else if (c < -0.7) { e.kind = 'front'; e.through = true; }
        else e.kind = 'corner';
        e.sameStreet = g === primary;
      } else if (!e.kind) {
        e.kind = c < -0.6 ? 'rear' : (c > 0.75 && e.abut === 'street' ? 'front' : 'side');
      }
    });
    /* context for the massing model: nearby lots, building footprints and street names, kept to a ring around the lot */
    const R0 = Math.max.apply(null, ring.map(p => len(sub(p, cen)))), Rc = R0 + Math.min(150, Math.max(90, R0));
    const near = p => len(sub(p, cen)) <= Rc;
    const context = { radius: Rc, parcels: [], buildings: [], streets: [] };
    nbrs.forEach(nb => { const cc = centroid(nb.poly.outer); if (near(cc) && area(nb.poly.outer) < 400000) context.parcels.push(nb.poly.outer); });
    (inp.buildings || []).forEach(f => ringsOf(f.geometry).forEach(g => {
      const r0 = tidy(g.outer.map(toFt)); if (r0.length < 3) return;
      const cc = centroid(r0); if (!near(cc)) return;
      const host = inRing(cc, ring) ? null : nbrAt(cc);
      context.buildings.push({ ring: r0, area: area(r0), own: inRing(cc, ring), cls: host ? String(host.props.PROPERTY_SUB_CLASS_DESCRIPTION || '') : '' });
    }));
    const seenSt = {};
    streets.forEach(st => { if (!st.name) return; for (let j = 0; j < st.pts.length - 1; j++) {
      const m2 = mul(add(st.pts[j], st.pts[j + 1]), 0.5), dd = len(sub(m2, cen));
      if (dd <= Rc * 0.92 && (!seenSt[st.name] || dd < seenSt[st.name].d)) seenSt[st.name] = { d: dd, at: m2, name: st.name };
    } });
    context.streets = Object.keys(seenSt).map(k2 => seenSt[k2]);
    const proj = (v) => ring.map(p => dot(p, v));
    const ext = v => { const q = proj(v); return Math.max.apply(null, q) - Math.min.apply(null, q); };
    const frontEdge = groups[primary].slice().sort((x, y) => y.len - x.len)[0];
    return {
      ring, area: A, hullArea: area(H), irregular: A / area(H) < 0.93, edges, toLL, toFt, cen, context,
      fN, fT, width: ext(fT), depth: ext(fN), frontage: gl(primary),
      corner: edges.some(e => e.kind === 'corner'), through: edges.some(e => e.through), landlocked, frontHow,
      frontStreet: frontEdge.street || null,
      alley: edges.some(e => e.abut === 'alley'),
      nextToHouse: edges.some(e => e.abut !== 'street' && /ONE FAMILY/i.test(e.nbrClass)),
      props: inp.parcel.properties || {}
    };
  }
  function centroid(r) {
    let x = 0, y = 0, s = 0;
    for (let i = 0; i < r.length; i++) { const a = r[i], b = r[(i + 1) % r.length], c = a[0] * b[1] - b[0] * a[1]; x += (a[0] + b[0]) * c; y += (a[1] + b[1]) * c; s += c; }
    return s ? [x / (3 * s), y / (3 * s)] : r[0];
  }
  function distToRing(p, r) { let d = 1e9; for (let i = 0; i < r.length; i++) d = Math.min(d, distSeg(p, r[i], r[(i + 1) % r.length])); return d; }

  /* ---------- 2. which district, which rules ---------- */
  function resolveDistrict(label, DIM) {
    const v = normKey(label); let best = null;
    Object.keys(DIM.districts).forEach(kx => { const n = normKey(kx); if (v === n || v.indexOf(n) === 0) { if (!best || n.length > normKey(best).length) best = kx; } });
    return best;
  }
  const isProtected = (label, DIM) => {
    if (!label) return false;
    const v = normKey(label);
    return (DIM.protected_prefixes || []).some(p => v.indexOf(normKey(p)) === 0);
  };
  const fmt = n => Math.round(n).toLocaleString('en-US');
  const ft = n => (Math.round(n * 10) / 10).toString().replace(/\.0$/, '') + ' ft';

  /* choose the building form (and, in the walkable districts, the building type) for a use */
  function pickForm(useId, dk, lot, DIM) {
    const D = DIM.districts[dk], um = Object.assign({}, DIM.use_models._default, DIM.use_models[useId] || {});
    const kind = um.form || 'building', flags = [];
    const out = { kind, um, flags, D, dk };
    if (D.family === 'unmodeled') { out.unavailable = D.why; return out; }
    if (D.family === 'walkable') {
      const T = DIM.building_types.types.filter(t => t.districts.indexOf(dk) >= 0);
      const want = kind === 'duplex' ? ['duplex', 'multiunit'] : kind === 'building' ? ['apartment', 'detached'] : [kind];
      let c = T.filter(t => want.indexOf(t.kind) >= 0);
      if (!c.length) { out.unavailable = 'Table 742.103.03 lists no ' + kind.replace('multiunit', 'multi-unit house').replace('rowhouse', 'row house') + ' building type for ' + dk + '.'; return out; }
      const w = lot.width, a = lot.area;
      let t;
      if (kind === 'apartment' || (kind === 'building' && c.some(x => x.kind === 'apartment'))) {
        const ap = c.filter(x => x.kind === 'apartment');
        t = ap.find(x => a >= x.area_min && (!x.area_max || a <= x.area_max));
        if (!t) {
          t = a < ap[0].area_min ? ap[0] : ap[ap.length - 1];
          flags.push(a < t.area_min
            ? 'The lot is ' + fmt(a) + ' sf. ' + t.label.split(' (')[0] + ' lots start at ' + fmt(t.area_min) + ' sf, so this would need a variance of development standards.'
            : 'The lot is ' + fmt(a) + ' sf, over the ' + fmt(t.area_max) + ' sf ceiling for the largest apartment type ' + dk + ' allows. Shown as one building of that type; a real project would split the site.');
        }
      } else if (kind === 'rowhouse') {
        t = c.slice().sort((x, y) => x.width_min - y.width_min)[0];
      } else {
        const fits = c.filter(x => w + 0.5 >= x.width_min).sort((x, y) => y.width_min - x.width_min);
        t = fits[0];
        if (!t) {
          t = c.slice().sort((x, y) => x.width_min - y.width_min)[0];
          flags.push('The lot is about ' + ft(w) + ' wide. The narrowest ' + (kind === 'detached' ? 'detached house' : 'type') + ' lot ' + dk + ' lists is ' + t.width_min + ' ft'
            + (kind === 'detached' ? '. A lot recorded before Dec. 20, 1989 can still take a house (Sec. 744-202.C).' : ', so this would need a variance of development standards.'));
        } else if (t.area_min && a + 1 < t.area_min && t.kind !== 'detached') {
          flags.push('Lot width picks this type (note 1 to the table), but the lot is ' + fmt(a) + ' sf against the ' + fmt(t.area_min) + ' sf the type lists.');
        }
      }
      if (kind === 'building' && t.kind !== 'apartment') flags.push('Modeled with the yards of the ' + t.label + ' type, the closest fit ' + dk + ' has for this lot.');
      out.type = t; out.cite = DIM.building_types.cite; out.label = t.label;
      return out;
    }
    if (D.family === 'dwelling_std') {
      if (['multiunit', 'rowhouse', 'apartment'].indexOf(kind) >= 0) { out.unavailable = dk + ' has lot standards for detached and two-family houses only (Table 744-201-1).'; return out; }
      if (kind === 'duplex') {
        if (!D.lot.two) { out.unavailable = dk + ' lists no two-family lot standard (Table 744-201-1).'; return out; }
        if (lot.area + 1 < D.lot.two.area || lot.width + 0.5 < D.lot.two.width)
          flags.push('A two-family lot in ' + dk + ' needs ' + fmt(D.lot.two.area) + ' sf and ' + D.lot.two.width + ' ft of width. This one has ' + fmt(lot.area) + ' sf and about ' + ft(lot.width) + '.');
      } else if (kind === 'detached' && (lot.area + 1 < D.lot.sf.area || lot.width + 0.5 < D.lot.sf.width)) {
        flags.push('Smaller than the ' + fmt(D.lot.sf.area) + ' sf, ' + D.lot.sf.width + ' ft lot ' + dk + ' calls for. A lot recorded before Dec. 20, 1989 can still take a house (Sec. 744-202.C).');
      }
      out.cite = D.cite; out.label = kind === 'duplex' ? 'Two-family house' : kind === 'detached' ? 'Detached house' : 'Building within the ' + dk + ' yards';
      return out;
    }
    if (D.family === 'multi_std') {
      out.project = kind === 'apartment' || kind === 'building';
      out.cite = D.cite;
      out.label = out.project ? 'Multifamily project' : kind === 'rowhouse' ? 'Attached dwellings' : kind === 'duplex' ? 'Two-family dwelling' : kind === 'multiunit' ? 'Triplex or fourplex' : 'Dwelling';
      return out;
    }
    if (D.family === 'mixed' && dk !== 'MU-1') {
      const T = DIM.mixed_types.types.filter(t => t.districts.indexOf(dk) >= 0);
      let t = T.find(x => lot.area <= x.area_max) || T[T.length - 1];
      out.type = t; out.cite = D.cite; out.label = t.label + ' building';
      if ((t.limited || []).indexOf(dk) >= 0) flags.push(t.label + ' buildings in ' + dk + ' are limited to blocks not designated a Pedestrian frontage (Table 742.105.02).');
      if (lot.area > t.area_max) flags.push('The lot is larger than the biggest building type ' + dk + ' lists; shown as one building.');
      return out;
    }
    out.cite = D.cite;
    out.label = D.family === 'cbd' ? 'Building at full lot coverage' : 'Building within the ' + dk + ' yards';
    return out;
  }

  /* the yard each lot line owes; returns per-edge {base, plane:{above, cite}|null, sky, rule, cite} */
  function assignYards(lot, F, ctx, DIM) {
    const D = F.D, dk = F.dk, fam = D.family, C = D[ctx] || D, rules = [], seen = {};
    const twoFront = !(ctx === 'compact' && ['D-3', 'D-4', 'D-5', 'D-5II', 'D-8'].indexOf(dk) >= 0);
    const note = (key, label, value, cite, extra) => { if (!seen[key]) { seen[key] = 1; rules.push({ label, value, cite, note: extra || '' }); } };
    const propExtra = (e, on) => {
      if (!on || !e.street || !e.street.row) return 0;
      return Math.max(0, e.street.row / 2 - e.street.dist);
    };
    /* corner lots with two front lines have no rear line (definition of Rear Lot Line, Sec. 740-202) */
    const kinds = lot.edges.map(e => e.kind);
    if (lot.corner && twoFront && fam !== 'walkable') {
      lot.edges.forEach((e, i) => { if (e.kind === 'rear') kinds[i] = 'side'; });
    }
    const sideCount = kinds.filter(k2 => k2 === 'side').length;
    const ys = lot.edges.map((e, i) => {
      const kind = kinds[i], y = { base: 0, plane: null, sky: null, kind };
      const prot = e.abut !== 'street' && isProtected(e.across, DIM);
      const cls = e.street ? e.street.cls : 'local', stName = e.street && e.street.name ? titleCase(e.street.name) : 'the street';
      const isStreetLine = kind === 'front' || kind === 'corner';

      if (fam === 'dwelling_std') {
        if (kind === 'front' || (kind === 'corner' && twoFront)) {
          const px = propExtra(e, (C.prop_row || []).indexOf(cls) >= 0);
          y.base = C.front[cls] + px;
          note('f' + cls + kind, kind === 'corner' ? 'Second front yard (corner lot)' : 'Front yard', ft(y.base), D.cite,
            stName + ' is a ' + CLASS_WORD[cls] + (px > 0.5 ? '; the table measures from the proposed right-of-way, ' + ft(px) + ' inside the lot line' : '') + (D.front_note ? '. ' + D.front_note : ''));
        } else if (kind === 'corner') {
          y.base = C.side; note('cs', 'Street-side yard (corner lot)', ft(y.base), D.cite, 'In the Compact area the second street line of a ' + dk + ' corner lot is a side line (Sec. 740-202, Front Lot Line)');
        } else if (kind === 'side') {
          y.base = C.side_combined && sideCount === 2 ? Math.max(C.side, C.side_combined / 2) : C.side;
          note('s', 'Side yards', C.side_combined ? C.side + ' ft each, ' + C.side_combined + ' ft combined' : ft(C.side) + ' each', D.cite,
            C.side_combined && sideCount === 2 ? 'Drawn as ' + ft(y.base) + ' on each side' : '');
        } else { y.base = C.rear; note('r', 'Rear yard', ft(y.base), D.cite); }
      }
      else if (fam === 'walkable') {
        const T = F.type, fr = DIM.frontages[D.frontage];
        if (kind === 'front') { y.base = fr.front; note('f', 'Front building line', ft(fr.front), DIM.frontages.cite, fr.name + ', ' + fr.range); }
        else if (kind === 'corner') { y.base = T.corner; note('c', 'Corner side yard', ft(T.corner), F.cite); }
        else if (kind === 'side') { y.base = T.side; note('s', 'Side yards', ft(T.side) + (T.kind === 'rowhouse' ? ' at the ends; none at party walls' : ''), F.cite); }
        else { y.base = T.rear; note('r', 'Rear yard', ft(T.rear), F.cite); }
      }
      else if (fam === 'multi_std') {
        if (isStreetLine) {
          const px = propExtra(e, (D.prop_row || []).indexOf(cls) >= 0);
          y.base = D.front[cls] + px; note('f' + cls, 'Front setback', ft(y.base), D.cite, stName + ' is a ' + CLASS_WORD[cls] + (px > 0.5 ? '; measured from the proposed right-of-way' : ''));
        } else if (F.project) { y.base = D.perimeter; note('p', 'Perimeter yard', ft(D.perimeter), D.cite); }
        else if (kind === 'side') { y.base = D.lot_side; note('s', 'Side yards', ft(D.lot_side), D.cite); }
        else { y.base = D.lot_rear; note('r', 'Rear yard', ft(D.lot_rear), D.cite); }
      }
      else if (fam === 'commercial' || fam === 'industrial') {
        const th = fam === 'commercial' ? C.trans_height : D.trans_height;
        if (isStreetLine) {
          const px = propExtra(e, !!C.front_prop_row);
          y.base = C.front + px; note('f', 'Front setback', ft(y.base), D.cite, px > 0.5 ? 'Measured from the proposed right-of-way of ' + stName : '');
        } else if (prot) {
          y.base = e.abut === 'alley' && C.trans_alley != null ? C.trans_alley : C.trans;
          y.plane = { above: th };
          note('t' + e.abut, 'Transitional yard' + (e.abut === 'alley' ? ' (across an alley)' : ''), ft(y.base), D.cite, 'This line faces ' + e.across + ', a protected district');
          note('th', 'Height along that yard', th + ' ft, then 1 ft up per 1 ft back', D.cite);
        } else {
          y.base = kind === 'rear' ? C.rear : C.side;
          note(kind === 'rear' ? 'r' : 's', kind === 'rear' ? 'Rear yard' : 'Side yards', y.base ? ft(y.base) : 'None required', D.cite);
        }
      }
      else if (fam === 'mixed') {
        if (isStreetLine) { y.base = D.front; note('f', 'Front setback', D.front ? ft(D.front) + ' minimum' : 'None required', D.cite); }
        else if (prot) {
          y.base = e.abut === 'alley' ? D.trans_alley : D.trans; y.plane = { above: D.trans_height };
          note('t' + e.abut, 'Transitional yard' + (e.abut === 'alley' ? ' (across an alley)' : ''), ft(y.base), D.cite, 'This line faces ' + e.across + ', a protected district');
          note('th', 'Height along that yard', D.trans_height + ' ft, then stepped back 1 ft per 1 ft (modeled)', D.cite);
        } else if (kind === 'rear') {
          y.base = e.abut === 'alley' ? D.rear_alley : D.rear;
          note('r', 'Rear yard', y.base ? ft(y.base) + (e.abut === 'alley' && D.rear_alley_cite ? ' off the alley' : '') : 'None required', e.abut === 'alley' && D.rear_alley_cite ? D.rear_alley_cite : D.cite);
        } else { y.base = D.side; note('s', 'Side yards', D.side ? ft(D.side) : 'None required', D.cite); }
      }
      else if (fam === 'cbd') {
        if (isStreetLine && D.sky) {
          y.sky = { tan: Math.tan(D.sky.angle * Math.PI / 180), cap: D.sky.cap, half: e.street ? e.street.dist : 30 };
          note('sky', 'Sky exposure plane', D.sky.angle + '\u00b0 from the street centerline, up to ' + D.sky.cap + ' ft', D.sky.cite, 'Upper floors step back from ' + stName + ' to stay under it');
        }
        note('cov', 'Lot coverage', '100%, no yards required', D.cite);
      }
      return y;
    });
    return { ys, rules };
  }
  const titleCase = s => String(s || '').toLowerCase().replace(/\b[a-z]/g, c => c.toUpperCase());

  /* envelope at a given height above grade; extraRear pushes the rear line in (used to draw a capped footprint) */
  function envelopeAt(lot, ys, h, extraRear) {
    let r = lot.ring;
    const back = i => lot.edges[i].kind === 'rear', hasRear = lot.edges.some(e => e.kind === 'rear' && e.onHull);
    lot.edges.forEach((e, i) => {
      if (!e.onHull) return;
      const y = ys[i]; let d = y.base;
      if (y.plane && h > y.plane.above) d += h - y.plane.above;
      if (y.sky) d = Math.max(d, Math.min(h, y.sky.cap) / y.sky.tan - y.sky.half);
      if (extraRear && (hasRear ? back(i) : y.kind !== 'front')) d += extraRear;   /* trim from the back of the lot, whatever the code calls that line */
      if (d > 0.01 && r.length >= 3) r = clip(r, e.a, mul(e.n, -1), d);
    });
    return r.length >= 3 ? r : [];
  }
  /* largest footprint of area <= target inside the ground envelope, trimmed from the back */
  function trimTo(lot, ys, h, target) {
    let lo = 0, hi = Math.max(lot.depth, lot.width), full = envelopeAt(lot, ys, h, 0);
    if (area(full) <= target + 1) return { poly: full, extra: 0 };
    for (let i = 0; i < 40; i++) { const m = (lo + hi) / 2; if (area(envelopeAt(lot, ys, h, m)) > target) lo = m; else hi = m; }
    return { poly: envelopeAt(lot, ys, h, hi), extra: hi };
  }

  /* ---------- 3 + 4. the study ---------- */
  function study(lot, label, ctx, DIM, use, opts) {
    opts = opts || {};
    const dk = resolveDistrict(label, DIM);
    if (!dk) return { ok: false, why: 'special', label };
    const useId = use ? use.id : null, F = pickForm(useId || '_generic', dk, lot, DIM), D = F.D, AS = DIM.assumptions, A = lot.area;
    if (!useId) F.um = Object.assign({}, F.um, { floors: 'max' });
    const base = { ok: true, dk, ctx, family: D.family, districtName: D.name, lot, form: F, flags: F.flags.slice() };
    if (F.unavailable) return Object.assign(base, { ok: false, why: 'form', message: F.unavailable });

    const { ys, rules } = assignYards(lot, F, ctx, DIM);
    const um = F.um, kind = F.kind, T = F.type;
    const housing = ['detached', 'duplex', 'multiunit', 'rowhouse', 'apartment'].indexOf(kind) >= 0 || um.units === 'apartment'
      || (!useId && ['dwelling_std', 'walkable', 'multi_std'].indexOf(D.family) >= 0);
    const ftf = housing ? AS.floor_to_floor.residential : AS.floor_to_floor.nonresidential;

    /* height and stories */
    let height = null, heightCite = D.cite, stories = null, hNote = '';
    if (D.family === 'dwelling_std') height = D.height;
    else if (D.family === 'walkable') { height = T.height; stories = T.stories; heightCite = F.cite; }
    else if (D.family === 'multi_std') {
      height = D.height;
      if (lot.nextToHouse) { height = D.height_by_house; hNote = 'Lowered from ' + D.height + ' ft because a neighbouring lot holds a single-family house'; }
    }
    else if (D.family === 'commercial') height = D[ctx].height;
    else if (D.family === 'mixed') {
      height = D.height;
      if (T) { stories = T.stories; if (height == null || T.height < height) { height = T.height; heightCite = DIM.mixed_types.cite; } }
      if (D.height_bonus) hNote = 'Up to ' + D.height_bonus + ' ft with the district\u2019s height bonuses (Sec. 742-105), not modeled';
    }
    else if (D.family === 'industrial') height = D.height;
    const unlimited = height == null;
    let nMax = unlimited ? AS.max_floors_modeled : Math.max(1, Math.floor(height / ftf + 1e-6));
    if (stories != null) nMax = Math.min(nMax, stories);          /* may be 2.5 */
    /* FAR tiers */
    let far = D.far || null, lsr = D.lsr || null, farCite = D.far_cite || D.cite;
    if (far && (D.far_exempt || []).indexOf(T ? T.kind : kind) >= 0) { far = null; lsr = null; }
    if (far) nMax = Math.min(nMax, far[far.length - 1][0]);
    const farFor = n => { if (!far) return null; const t = far.find(x => Math.ceil(n) <= x[0]); return t ? t[1] : null; };
    rules.push({ label: 'Height', value: unlimited ? 'No limit in feet' : height + ' ft' + (stories ? ' or ' + stories + ' stories, whichever is less' : ''), cite: heightCite, note: hNote });

    /* coverage */
    let cov = null, covCite = '', covLabel = '';
    if (D.family === 'dwelling_std') {
      const os = dk === 'D-A' && A > 130680 ? 0.5 : D.open_space;
      cov = 1 - os; covCite = D.cite; covLabel = Math.round(os * 100) + '% of the lot stays open';
    } else if (D.family === 'walkable' && T.open_space != null) { cov = 1 - T.open_space; covCite = F.cite; covLabel = Math.round(T.open_space * 100) + '% of the lot stays open'; }
    else if (D.family === 'mixed' && D.open_space) { cov = 1 - D.open_space; covCite = D.cite; covLabel = Math.round(D.open_space * 100) + '% open space minimum'; }
    if (cov != null) rules.push({ label: 'Open space', value: covLabel, cite: covCite, note: 'Caps the footprint at ' + fmt(cov * A) + ' sf' });
    if (far) rules.push({ label: 'Floor area ratio', value: far.map(t => (t[0] > 900 ? '24+' : 'to ' + t[0]) + ' floors: ' + t[1].toFixed(2)).join(' // '), cite: farCite, note: '' });
    if (lsr) rules.push({ label: 'Livability space ratio', value: lsr.toFixed(2), cite: farCite, note: 'Open, non-vehicle ground per square foot of floor area (Sec. 740-303.E)' });
    if (T && T.open_space_per_unit) rules.push({ label: 'Open space', value: T.open_space_per_unit + ' sf per unit', cite: F.cite, note: '' });

    /* parking rule */
    const PR = DIM.parking_rules, P = { stallsFor: () => 0, label: 'Not modeled', exempt: null, constrains: false, unknown: !um.parking };
    const bb = PR.mile_square_bbox, ll = lot.toLL(lot.cen);
    const inMile = bb && ll[0] >= bb[0] && ll[0] <= bb[2] && ll[1] >= bb[1] && ll[1] <= bb[3];
    const surfaceForm = ['detached', 'duplex', 'multiunit', 'rowhouse'].indexOf(kind) < 0;
    if (PR.none_districts.indexOf(dk) >= 0) P.exempt = 'No off-street parking is required in ' + dk + '.';
    else if (inMile) P.exempt = 'No off-street parking is required in the Mile Square.';
    else if (A < PR.none_under_lot_sf && PR.none_under_lot_except.indexOf(useId) < 0) P.exempt = 'No off-street parking is required on a lot under ' + fmt(PR.none_under_lot_sf) + ' sf.';
    if (P.exempt) { P.label = 'None required'; P.unknown = false; }
    else if (PR.flat_districts[dk]) {
      const per = PR.flat_districts[dk]; P.unknown = false; P.constrains = surfaceForm;
      P.label = '1 per ' + per + ' sf of floor area, whatever the use'; P.stallsFor = (g) => Math.ceil(g / per - 1e-9);
    } else if (um.parking) {
      const pk = um.parking; P.label = um.plabel || ''; P.constrains = surfaceForm;
      P.stallsFor = (g, u, n) => pk.unit != null ? Math.ceil(u * (pk.unit_over3 != null && n > 3 ? pk.unit_over3 : pk.unit) - 1e-9)
        : pk.room != null ? Math.ceil(u * pk.room - 1e-9)
        : Math.max(pk.min || 0, Math.ceil(g / pk.per - 1e-9));
    }

    if (opts.transit && DIM.tod && !P.exempt && !P.unknown) {     /* the 30% cut near a sheltered transit stop, when the visitor says it applies */
      const base = P.stallsFor, k3 = DIM.tod.transit_parking.factor;
      P.stallsFor = (g, u, n2) => Math.ceil(base(g, u, n2) * k3 - 1e-9);
      P.label += '; less 30% for transit'; P.transit = true;
    }

    /* units */
    const env1 = envelopeAt(lot, ys, ftf, 0), E = area(env1);
    const envW = env1.length ? (function () { const q = env1.map(p => dot(p, lot.fT)); return Math.max.apply(null, q) - Math.min.apply(null, q); })() : 0;
    let fixedUnits = null, unitNote = '', unitWord = 'homes';
    const perUnitGross = AS.apartment_net_sf / AS.efficiency;
    if (kind === 'detached') fixedUnits = 1;
    else if (kind === 'duplex') fixedUnits = 2;
    else if (kind === 'multiunit') fixedUnits = T && T.units_max ? T.units_max : 4;
    else if (kind === 'rowhouse') {
      const row = T && T.kind === 'rowhouse';
      const uw = row ? T.width_min : (D.attached_frontage || 20), ua = row ? T.area_min : (D.lot && D.lot.attached) || 0;
      fixedUnits = Math.max(0, Math.min(row && T.units_max ? T.units_max : 99, Math.floor((envW + 0.5) / uw), ua ? Math.floor(A / ua) : 99));
      unitNote = uw + ' ft of width' + (ua ? ' and ' + fmt(ua) + ' sf of lot' : '') + ' per house' + (row || D.attached_frontage ? '' : ' (a working assumption; ' + dk + ' sets no row-house width)');
      if (fixedUnits < 2) base.flags.push('Row houses need at least two side by side. After the end yards this lot has about ' + ft(envW) + ' of buildable width, room for ' + fixedUnits + ' at ' + uw + ' ft each.');
    }
    const unitsFor = g => {
      if (fixedUnits != null) return fixedUnits;
      if (kind === 'apartment' || um.units === 'apartment') { let u = Math.floor(g / perUnitGross + 1e-9); if (T && T.units_max) u = Math.min(u, T.units_max); return u; }
      if (um.parking && um.parking.room != null) return Math.floor(g / AS.hotel_gross_sf_per_room + 1e-9);
      return null;
    };
    if (um.parking && um.parking.room != null) unitWord = 'rooms';

    /* transit-oriented development overlay (Sec. 742-207): who it binds, and how big a use it lets in by right */
    const TD = DIM.tod, tin = opts.tod || {}, tod = { inOverlay: !!tin.inOverlay, applies: false };
    if (tod.inOverlay && TD) {
      if (TD.exempt_prefixes.some(px => normKey(dk).indexOf(normKey(px)) === 0)) tod.exempt = dk + ' is exempt: the overlay does not bind D-, CBD- or I- districts';
      else if (tin.historic) tod.exempt = 'Exempt: lots in a locally designated historic area answer to the IHPC instead';
      else tod.applies = true;
    }
    if (tod.applies) {
      rules.push({ label: 'TOD design standards', value: 'Apply', cite: TD.design.cite, note: TD.design.text });
      const sp = useId && TD.specific[useId];
      if (sp) tod.specific = { text: sp.text, barred: !!sp.barred, tooBig: !!(sp.max_lot && A > sp.max_lot), cite: TD.specific_cite };
      if (use && TD.scale_groups.indexOf(use.group) >= 0) {
        if (TD.scale_districts.indexOf(dk) < 0) tod.scaleNote = TD.scale_cite + ' has no column for ' + dk + ', so it sets no size tiers here.';
        else {
          const cat = TD.use_category[useId] || 'retail', sc = TD.scale[cat];
          let capP = 0, capS = 0, run = 'P';
          for (const t of sc.tiers) {
            const st = t[2][dk], mx = t[0] == null ? Infinity : t[0];
            if (st === 'P' && run === 'P') { capP = mx; capS = mx; }
            else if (st === 'P' || st === 'S') { run = 'S'; capS = mx; }
            else break;
          }
          tod.scale = { cat, label: sc.label, unit: sc.unit, capP, capS, cite: TD.scale_cite };
        }
      }
    }

    /* site pool: what is left for building + parking once the front yards are taken out */
    const frontOnly = (function () { let r = lot.ring; lot.edges.forEach((e, i) => { if (e.onHull && (ys[i].kind === 'front' || ys[i].kind === 'corner') && ys[i].base > 0.01 && r.length >= 3) r = clip(r, e.a, mul(e.n, -1), ys[i].base); }); return area(r); })();
    const sitePool = frontOnly;

    function solve(n, parked) {
      const nC = Math.ceil(n), w = k => (k === nC && n < nC ? n - (nC - 1) : 1);
      const Fk = []; for (let k2 = 1; k2 <= nC; k2++) Fk.push(area(envelopeAt(lot, ys, k2 * ftf, 0)));
      const gfa = f => Fk.reduce((s, a2, i) => s + w(i + 1) * Math.min(f, a2), 0);
      const fr = farFor(n);
      const stalls = f => { const g = gfa(f); return P.stallsFor(g, unitsFor(g) || 0, n); };
      const V = f => (parked && P.constrains && !P.exempt ? stalls(f) * AS.sqft_per_stall : 0);
      const cons = [
        { key: 'yards', label: D.family === 'cbd' ? 'the lot lines (full coverage is allowed)' : 'the required yards', cite: D.family === 'walkable' ? F.cite : D.cite, ok: f => f <= Fk[0] + 1e-6 },
        cov != null && { key: 'open', label: 'the open-space minimum', cite: covCite, ok: f => f <= cov * A + 1e-6 },
        fr != null && { key: 'far', label: 'the floor area ratio (' + fr.toFixed(2) + ')', cite: farCite, ok: f => gfa(f) <= fr * A + 1e-6 },
        lsr != null && { key: 'lsr', label: 'the livability space ratio (' + lsr.toFixed(2) + ')', cite: farCite, ok: f => A - f - V(f) >= lsr * gfa(f) - 1e-6 },
        T && T.open_space_per_unit && { key: 'osu', label: 'open space per unit', cite: F.cite, ok: f => A - f >= T.open_space_per_unit * (unitsFor(gfa(f)) || 0) - 1e-6 },
        parked && P.constrains && !P.exempt && { key: 'parking', label: 'required parking', cite: PR.cite, ok: f => f + V(f) <= sitePool + 1e-6 },
        tod.scale && isFinite(tod.scale.capP) && { key: 'tod', label: 'the TOD overlay\u2019s by-right size for ' + tod.scale.label, cite: tod.scale.cite,
          ok: f => (tod.scale.unit === 'rooms' ? (unitsFor(gfa(f)) || 0) : gfa(f)) <= tod.scale.capP + 1e-6 }
      ].filter(Boolean);
      const maxUnder = c => { if (c.ok(Fk[0])) return Fk[0]; let lo = 0, hi = Fk[0]; for (let i = 0; i < 44; i++) { const m = (lo + hi) / 2; if (c.ok(m)) lo = m; else hi = m; } return lo; };
      let f = Fk[0], binding = cons[0];
      cons.forEach(c => { const m = maxUnder(c); if (m < f - 0.5) { f = m; binding = c; } });
      /* stalls come in whole numbers, so nudge down until every test passes together */
      for (let i = 0; i < 60 && f > 0 && !cons.every(c => c.ok(f)); i++) f = Math.max(0, f - Math.max(1, f * 0.01));
      const g = gfa(f), u = unitsFor(g), st = P.exempt || P.unknown ? 0 : P.stallsFor(g, u || 0, n);
      return { n, footprint: f, gfa: g, units: u, stalls: st, parkArea: st * AS.sqft_per_stall, binding: { key: binding.key, label: binding.label, cite: binding.cite },
        floors: Fk.map((a2, i) => ({ k: i + 1, area: Math.min(f, a2) * w(i + 1), stepped: a2 < Fk[0] - 1 })), far: fr };
    }

    /* how many floors: the use's typical start, the code's ceiling, or the caller's choice */
    const opt = []; for (let n = 1; n <= Math.floor(nMax); n++) opt.push(n); if (nMax % 1) opt.push(nMax);
    const score = r => (r.units != null && fixedUnits == null ? r.units * 1e6 : 0) + r.gfa;
    let best = opt[0], bs = -1;
    const cap = unlimited ? Math.min(nMax, AS.unlimited_default_floors) : nMax;
    /* ties go to the taller building: same floor area on less ground */
    opt.filter(n => n <= cap).forEach(n => { const s = score(solve(n, true)); if (s >= bs - 0.5) { bs = Math.max(bs, s); best = n; } });
    const def = um.floors === 'max' ? best : Math.min(nMax, um.floors || 1);
    let n = opts.floors != null ? opts.floors : def;
    if (opt.indexOf(n) < 0) n = opt.reduce((a2, b2) => Math.abs(b2 - n) < Math.abs(a2 - n) ? b2 : a2, opt[0]);

    const Z = solve(n, false), K = solve(n, true);
    const tz = trimTo(lot, ys, ftf, Z.footprint), tk = trimTo(lot, ys, ftf, K.footprint);
    Z.poly = tz.poly; K.poly = tk.poly;
    /* massing: one slab per floor (upper floors follow the same back line and any step-backs),
       and the as-of-right envelope as a stack of shells, merged where it does not step */
    const slabs = (t) => { const nC = Math.ceil(n), o = []; for (let k2 = 1; k2 <= nC; k2++) {
      const half = k2 === nC && n < nC, z0 = (k2 - 1) * ftf, z1 = half ? z0 + ftf * (n - (nC - 1)) : k2 * ftf;
      const poly = k2 === 1 ? t.poly : envelopeAt(lot, ys, k2 * ftf, t.extra);
      if (poly.length >= 3) o.push({ k: k2, z0, z1, poly, half });
    } return o; };
    const top = unlimited ? (Math.ceil(n) + 2) * ftf : height, shells = [];
    for (let z0 = 0; z0 < top - 0.01; z0 += ftf) {
      const z1 = Math.min(top, z0 + ftf), poly = envelopeAt(lot, ys, z1, 0);
      if (poly.length < 3) break;
      const last = shells[shells.length - 1];
      if (last && Math.abs(area(last.poly) - area(poly)) < 1) last.z1 = z1; else shells.push({ z0, z1, poly });
    }
    const massing = { parked: slabs(tk), zoning: slabs(tz), shells, top, open: unlimited, ftf };
    if (T && T.units_min && K.units != null && K.units < T.units_min && kind === 'apartment')
      base.flags.push('That is under the ' + T.units_min + ' units this building type starts at (' + F.cite + ').');
    let splits = null;
    if (['detached', 'duplex', 'multiunit'].indexOf(kind) >= 0) {
      const wm = T && T.width_min ? T.width_min : D.lot ? (kind === 'duplex' && D.lot.two ? D.lot.two.width : D.lot.sf && D.lot.sf.width) : null;
      const am = T && T.area_min ? T.area_min : D.lot ? (kind === 'duplex' && D.lot.two ? D.lot.two.area : D.lot.sf && D.lot.sf.area) : null;
      if (wm && am) { const k2 = Math.min(Math.floor((lot.frontage + 0.5) / wm), Math.floor((A + 1) / am)); if (k2 >= 2) splits = { n: k2, width: wm, area: am, cite: T ? F.cite : D.cite }; }
    }
    if (A > 87120) base.flags.push('At ' + (A / 43560).toFixed(1) + ' acres this is a site, not a lot. One building is a crude stand-in for what a site plan would do with it.');
    if (lot.irregular) base.flags.push('This lot has an irregular outline. Yards are applied to its outer lines only, so treat the envelope as rough.');
    if (lot.landlocked) base.flags.push('No street line was found on this parcel, so the front was guessed from the nearest street.');
    else if (lot.corner && lot.frontHow !== 'address') base.flags.push('Corner lot: the shorter street line was taken as the front.');
    if (lot.through) base.flags.push('Through lot: both street lines are treated as fronts.');

    return Object.assign(base, {
      useId, kind, housing, unitWord, unitNote, fixedUnits, perUnitGross, splits,
      yards: ys, rules, envelope: { poly: env1, area: E }, sitePool, massing,
      floors: { n, def, max: nMax, options: opt, unlimited, ftf, height },
      zoning: Z, parked: K, tod,
      parking: { label: P.label, exempt: P.exempt, unknown: P.unknown, constrains: P.constrains && !P.exempt, transit: !!P.transit,
        cite: PR.cite + (P.transit ? ' // ' + DIM.tod.transit_parking.cite : ''), note: PR.transit_note }
    });
  }

  /* one line per by-right use, for the "also allowed here" table */
  function menu(lot, label, ctx, DIM, uses, isByRight, opts) {
    const o2 = Object.assign({}, opts || {}); delete o2.floors;
    const rows = [];
    (DIM.by_right_menu || []).forEach(id => {
      const u = uses.find(x => x.id === id); if (!u || !isByRight(u)) return;
      const s = study(lot, label, ctx, DIM, u, o2);
      if (s.ok && !(s.tod.specific && s.tod.specific.barred)) rows.push({ use: u, s });
    });
    return rows;
  }

  root.LotYield = { analyzeLot, study, menu, resolveDistrict, area, fmt, ft, _geom: { clip, hull, inRing, signedArea, tidy, ftPerDeg } };
})(typeof window !== 'undefined' ? window : globalThis);
