#!/usr/bin/env python3
"""Map data pipeline (Python half of the byte-identical pair).

Byte-identical twin of map-data.mjs: reads data/Inhabitants-of-Toril.json +
data/gis/layers/*.geojson and writes the same map/ outputs as the Node
builder. Determinism notes:
  - places.json rows sorted by id, characters.json keys sorted, charIds sorted;
  - JSON dumps: ensure_ascii=False, compact separators (matches JSON.stringify);
  - the same name normalization: lower, ё→е, NFKD, strip combining marks,
    [^a-z0-9а-я]+ → space;
  - the same representative-point logic (DMS centroid string → bbox center).
"""
import json
import math
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ids import canonical_id  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# portable layout: ROOT is the bundle root (data/ inside it);
# repo layout: ROOT is scripts/portable (data/ at the repo root).
DATA = os.path.join(ROOT, 'data')
if not os.path.isdir(DATA):
    DATA = os.path.join(ROOT, '..', 'data')
GIS = os.path.join(DATA, 'gis', 'layers')

MATCH_LAYERS = [
    ('srf_civ_populated_places_pt', ['settlement', 'temporary_settlement', 'district'], 'surface'),
    ('srf_civ_important_sites_pt', ['important_site', 'natural_landmark'], 'surface'),
    ('srf_con_named_regions_pg', ['region'], 'surface'),
    ('srf_nat_land_regions_pg', ['landform', 'mountain_range', 'region'], 'surface'),
    ('srf_nat_lakes_pg', ['lake'], 'surface'),
    ('srf_nat_rivers_ln', ['river'], 'surface'),
    ('srf_nat_landmarks_pt', ['natural_landmark'], 'surface'),
    ('srf_nat_marine_regions_pg', ['marine_region'], 'surface'),
    ('srf_nat_ocean_pg', ['marine_region', 'region'], 'surface'),
    ('srf_nat_land_pg', ['island', 'region', 'landform'], 'surface'),
    ('srf_nat_land_cover_pg', [], 'surface'),
    ('srf_nat_lake_islands_pg', ['island'], 'surface'),
    ('srf_civ_pathways_ln', [], 'surface'),
    ('udk_civ_populated_places_pt', ['settlement', 'temporary_settlement'], 'underdark'),
    ('udk_civ_important_sites_pt', ['important_site'], 'underdark'),
    ('udk_con_named_regions_pg', ['region'], 'underdark'),
    ('udk_nat_domains_pg', ['region', 'landform'], 'underdark'),
    ('udk_nat_landforms_pg', ['landform'], 'underdark'),
    ('udk_nat_lakes_pg', ['lake'], 'underdark'),
    ('udk_nat_landmarks_pt', ['natural_landmark'], 'underdark'),
]

BASemap_LAYERS = [
    ('coastlines_pg', 'coastline', 0.08),
    ('srf_nat_ocean_pg', 'ocean', 0.15),
    ('srf_nat_land_pg', 'land', 0.08),
    ('srf_nat_lakes_pg', 'lakes', 0.06),
    ('srf_nat_rivers_ln', 'rivers', 0.045),
    ('srf_con_named_regions_pg', 'regions', 0.1),
    ('srf_nat_land_regions_pg', 'landregions', 0.12),
]

WORD_RE = re.compile(r'[^a-z0-9а-я]+')
# JS String.prototype.trim() character set (WhiteSpace incl. BOM + line terminators)
_STRIP_RE = re.compile(r'^[\s\ufeff\u2028\u2029]+|[\s\ufeff\u2028\u2029]+\Z')
DMS_RE = re.compile(
    r'(\d+)[°\s]+(\d+)[′\s]+(\d+(?:\.\d+)?)["″\s]*([NS])\s*'
    r'(\d+)[°\s]+(\d+)[′\s]+(\d+(?:\.\d+)?)["″\s]*([EW])', re.I)


def normalize_name(s):
    if not isinstance(s, str) or not s:
        return None
    t = s.lower().replace('ё', 'е')
    t = unicodedata.normalize('NFKD', t)
    t = ''.join(ch for ch in t if not unicodedata.combining(ch))
    t = WORD_RE.sub(' ', t).strip()
    t = re.sub(r'\s+', ' ', t)
    return t or None


def js_round(x):
    """JS Math.round: half-up towards +infinity (Python round is banker's)."""
    return math.floor(x + 0.5)


def round6(v):
    r = js_round(v * 1e6)
    return (r // 1000000) if r % 1000000 == 0 else r / 1000000


def js_num3(m):
    """milli-units -> JS number repr: int when whole, else milli fraction."""
    if m % 1000 == 0:
        return m // 1000
    return m / 1000


def first_coord(geom):
    def walk(node):
        if not isinstance(node, list):
            return None
        if len(node) >= 2 and isinstance(node[0], (int, float)) and isinstance(node[1], (int, float)):
            return node
        for child in node:
            r = walk(child)
            if r:
                return r
        return None
    return walk(geom['coordinates'])


def represent_point(ft):
    p = ft.get('properties') or {}
    cen = p.get('geog_extent_centroid_fria')
    lon = lat = None
    if isinstance(cen, str):
        m = DMS_RE.search(cen)
        if m:
            lat = (int(m[1]) + int(m[2]) / 60 + float(m[3]) / 3600) * (-1 if m[4].upper() == 'S' else 1)
            lon = (int(m[5]) + int(m[6]) / 60 + float(m[7]) / 3600) * (-1 if m[8].upper() == 'W' else 1)
    if lon is not None and lat is not None:
        return [round6(lon), round6(lat)]
    if isinstance(cen, list) and len(cen) >= 2 and isinstance(cen[0], (int, float)):
        return [round6(cen[0]), round6(cen[1])]
    c = first_coord(ft['geometry'])
    if ft['geometry']['type'] in ('MultiPoint', 'Point'):
        return [round6(c[0]), round6(c[1])] if c else None
    # bbox center walk
    box = [math.inf, math.inf, -math.inf, -math.inf]

    def walk_rings(node):
        if not isinstance(node, list):
            return
        if node and isinstance(node[0], (int, float)):
            x, y = node[0], node[1]
            if x < box[0]: box[0] = x
            if y < box[1]: box[1] = y
            if x > box[2]: box[2] = x
            if y > box[3]: box[3] = y
            return
        for child in node:
            walk_rings(child)
    walk_rings(ft['geometry']['coordinates'])
    if box[0] is math.inf:
        return None
    return [round6((box[0] + box[2]) / 2), round6((box[1] + box[3]) / 2)]


def extent_bbox(ft):
    p = ft.get('properties') or {}
    b = p.get('geog_extent_bbox_fria')
    if isinstance(b, dict) and all(k in b for k in ('east', 'south', 'west', 'north')):
        return [round6(b['west']), round6(b['south']), round6(b['east']), round6(b['north'])]
    return None


def load_layer_index():
    by_name = {}
    by_uuid = {}
    for spec in MATCH_LAYERS:
        layer, _kinds, scope = spec
        path = os.path.join(GIS, layer + '.geojson')
        if not os.path.exists(path):
            continue
        with open(path, encoding='utf-8') as f:
            raw = json.load(f)
        for ft in raw['features']:
            p = ft.get('properties') or {}
            uuid = p.get('uuid')
            if not uuid:
                continue
            entry = {
                'layer': layer, 'uuid': uuid, 'feature': ft,
                'rank': p.get('feature_rank'), 'visible': p.get('is_visible') is not False,
                'scope': scope,
            }
            by_uuid[layer + '\0' + uuid] = entry
            alt = p.get('name_alt_en_str') or []
            if isinstance(alt, str):
                alt = [alt]
            for nm in [p.get('name_en')] + list(alt):
                n = normalize_name(nm)
                if not n or n == 'unnamed':
                    continue
                by_name.setdefault(n, []).append(entry)
    # dedupe same feature reachable via several names/aliases
    for key, lst in by_name.items():
        seen = set()
        out = []
        for e in lst:
            k = e['layer'] + '\0' + e['uuid']
            if k not in seen:
                seen.add(k)
                out.append(e)
        by_name[key] = out
    return by_name, by_uuid


def build_map_data(out_dir, characters, places, log=print):
    by_name, by_uuid = load_layer_index()

    resolved = {}
    report = {'matched': [], 'auto': [], 'pending': [], 'not_found': [], 'out_of_scope': [], 'ambiguous': []}
    for pl in places:
        gm = pl.get('geo_match') or {}
        if gm.get('status') == 'matched' and gm.get('feature_uuid') and gm.get('layer_id'):
            entry = by_uuid.get(gm['layer_id'] + '\0' + gm['feature_uuid'])
            if entry:
                pt = represent_point(entry['feature'])
                if pt:
                    resolved[pl['id']] = {
                        'layer': entry['layer'], 'uuid': entry['uuid'],
                        'lon': pt[0], 'lat': pt[1], 'bbox': extent_bbox(entry['feature']),
                        'method': 'confirmed', 'rank': entry['rank'], 'visible': entry['visible'],
                    }
                    report['matched'].append(pl['id'])
                    continue
            report['pending'].append({'id': pl['id'], 'name': pl.get('name'), 'reason': 'layer file missing from export'})
            continue
        if gm.get('status') == 'out_of_scope':
            report['out_of_scope'].append(pl['id'])
            continue
        if gm.get('status') == 'not_found':
            report['not_found'].append(pl['id'])
            continue
        cand = [normalize_name(x) for x in [pl.get('name')] + list(pl.get('observed_names') or [])]
        uniq = []
        for c in cand:
            if c and c not in uniq:
                uniq.append(c)
        hits = {}
        for n in uniq:
            for hit in by_name.get(n, []):
                hits[hit['uuid']] = hit
        if not hits:
            report['pending'].append({'id': pl['id'], 'name': pl.get('name'), 'reason': 'no name candidates in GIS'})
            continue
        scope = 'underdark' if pl.get('scope_hint') == 'underdark' else 'surface'
        filtered = [h for h in hits.values() if h['scope'] == scope]
        usable = filtered if filtered else list(hits.values())
        UNIMPORTANT = {'srf_nat_land_pg'}  # world-scale polygons are not a "location"
        if len(usable) == 1 and usable[0]['layer'] not in UNIMPORTANT:
            h = usable[0]
            pt = represent_point(h['feature'])
            if pt:
                resolved[pl['id']] = {
                    'layer': h['layer'], 'uuid': h['uuid'],
                    'lon': pt[0], 'lat': pt[1], 'bbox': extent_bbox(h['feature']),
                    'method': 'auto_name', 'rank': h['rank'], 'visible': h['visible'],
                }
                report['auto'].append(pl['id'])
                continue
        report['ambiguous'].append({
            'id': pl['id'], 'name': pl.get('name'),
            'candidates': [{'layer': h['layer'], 'name': h['feature']['properties'].get('name_en')} for h in usable[:5]],
        })

    # character binding. Only characters that are "present" (alive, undead or
    # imprisoned) are counted, and each one is bound to exactly ONE place. The
    # candidate fields are tried in a fixed order; inside a field the candidates
    # are tried in order. A candidate place is suitable when its geo_match is
    # confirmed and it has coordinates; otherwise its parent chain is walked.
    # First suitable place wins. (Twin of map-data.mjs step 2.)
    place_by_id = {pl['id']: pl for pl in places}
    places_by_name = {}  # normalized name -> [place ids] in places order
    for pl in places:
        alt = pl.get('observed_names') or []
        if isinstance(alt, str):
            alt = [alt]
        for nm in [pl.get('name')] + list(alt):
            n = normalize_name(nm)
            if not n or n == 'unnamed':
                continue
            lst = places_by_name.setdefault(n, [])
            if pl['id'] not in lst:
                lst.append(pl['id'])

    def is_matched(pid):
        pl = place_by_id.get(pid)
        return pl is not None and (pl.get('geo_match') or {}).get('status') == 'matched' and pid in resolved

    def suitable_place(place_id):
        pid = place_id
        seen = set()
        while pid and pid not in seen:
            seen.add(pid)
            pl = place_by_id.get(pid)
            if pl is None:
                return None
            if is_matched(pid):
                return pid
            pid = pl.get('parent_place_id') or None
        return None

    def push_unique(out, v):
        if v not in out:
            out.append(v)

    def candidates_for_name(name):
        out = []
        if not isinstance(name, str):
            return out
        text = _STRIP_RE.sub('', name)
        if not text:
            return out
        if text in place_by_id:
            out.append(text)
        for pid in places_by_name.get(normalize_name(text) or '', []):
            push_unique(out, pid)
        return out

    def name_list_parts(text):
        # "Candlekeep, Sword Coast": the whole string first, then its parts.
        whole = _STRIP_RE.sub('', text)
        parts = [_STRIP_RE.sub('', s) for s in re.split(r'[,;]', text)]
        parts = [p for p in parts if p]
        out = []
        for p in [whole] + parts:
            if p:
                push_unique(out, p)
        return out

    def binding_steps(c):
        steps = []
        mll = c.get('most_likely_location')
        if isinstance(mll, dict) and isinstance(mll.get('place_id'), str) and mll.get('place_id'):
            steps.append(('most_likely_location', [mll['place_id']]))
        pbl = c.get('personal_base_location')
        if (isinstance(pbl, dict) and isinstance(pbl.get('nearest_smallest_map_location'), str)
                and pbl.get('nearest_smallest_map_location')):
            steps.append(('personal_base_location', [pbl['nearest_smallest_map_location']]))
        if isinstance(c.get('homeland'), str):
            ids = []
            for nm in name_list_parts(c['homeland']):
                for pid in candidates_for_name(nm):
                    push_unique(ids, pid)
            steps.append(('homeland', ids))
        for field in ('important_locations', 'active_regions', 'locations'):
            ids = []
            if isinstance(c.get(field), list):
                for nm in c[field]:
                    for pid in candidates_for_name(nm):
                        push_unique(ids, pid)
            steps.append((field, ids))
        return steps

    PRESENT_STATUSES = {'confirmed_alive', 'presumed_alive', 'undead', 'imprisoned'}
    unique_chars = {}  # canonical id -> record (last occurrence wins, like build.py)
    for c in characters:
        if (c or {}).get('processing_status') != 'processed':
            continue
        unique_chars[canonical_id(c.get('id_name'))] = c
    present = [c for c in unique_chars.values() if c.get('status') in PRESENT_STATUSES]
    bound = {}  # canonical char id -> place id
    binding_by_field = {}
    for c in present:
        cid = canonical_id(c.get('id_name'))
        for field, candidate_ids in binding_steps(c):
            hit = next((pid for pid in (suitable_place(x) for x in candidate_ids) if pid is not None), None)
            if hit is not None:
                bound[cid] = hit
                binding_by_field[field] = binding_by_field.get(field, 0) + 1
                break
    direct_chars = {}  # place id -> [canonical char ids]
    for cid, pid in bound.items():
        direct_chars.setdefault(pid, []).append(cid)

    place_rows = []
    for pl in places:
        r = resolved.get(pl['id'])
        ids = direct_chars.get(pl['id'], [])
        row = {
            'id': pl['id'],
            'name': pl.get('name'),
            'aliases': (pl.get('observed_names') or [])[:8],
            'kind': pl.get('kind_hint'),
            'scope': pl.get('scope_hint'),
            'parent': pl.get('parent_place_id'),
            'chars': len(ids),
            'charIds': sorted(ids),
        }
        if r:
            row['layer'] = r['layer']
            row['uuid'] = r['uuid']
            row['lon'] = r['lon']
            row['lat'] = r['lat']
            row['bbox'] = r['bbox']
            row['method'] = r['method']
            row['rank'] = r['rank']
            row['visible'] = r['visible'] is not False
        else:
            row['unresolved'] = True
        place_rows.append(row)
    place_rows.sort(key=lambda r: r['id'])

    # bound character -> its single place id; dict insertion order = sorted
    # char ids (same as the Node twin)
    char_rows = {}
    for cid in sorted(bound.keys()):
        char_rows[cid] = bound[cid]

    basemap = build_basemap()

    os.makedirs(out_dir, exist_ok=True)

    def dumps(v):
        return json.dumps(v, ensure_ascii=False, separators=(',', ':'))

    with open(os.path.join(out_dir, 'places.json'), 'w', encoding='utf-8') as f:
        f.write(dumps(place_rows) + '\n')
    with open(os.path.join(out_dir, 'characters.json'), 'w', encoding='utf-8') as f:
        f.write(dumps(char_rows) + '\n')
    with open(os.path.join(out_dir, 'report.json'), 'w', encoding='utf-8') as f:
        f.write(json.dumps({
            'totalPlaces': len(places),
            'confirmed': len(report['matched']),
            'autoMatched': len(report['auto']),
            'unresolved': len(report['pending']),
            'notFound': len(report['not_found']),
            'outOfScope': len(report['out_of_scope']),
            'ambiguous': len(report['ambiguous']),
            'presentChars': len(present),
            'charsOnMap': len(bound),
            'bindingByField': binding_by_field,
            'ambiguousDetails': report['ambiguous'],
            'pendingSample': report['pending'][:30],
        }, ensure_ascii=False, indent=2) + '\n')
    for name, fc in basemap.items():
        with open(os.path.join(out_dir, 'basemap-' + name + '.geojson'), 'w', encoding='utf-8') as f:
            f.write(dumps(fc) + '\n')
    log(f"map data: {len(place_rows)} places ({len(report['matched'])} confirmed, {len(report['auto'])} auto, "
        f"{len(report['pending']) + len(report['not_found']) + len(report['out_of_scope']) + len(report['ambiguous'])} unresolved), "
        f"{len(bound)} of {len(present)} present characters bound")
    return place_rows, char_rows, report


def simplify_ring(ring, keep):
    out = []
    last = None
    for p in ring:
        if last is None or abs(p[0] - last[0]) + abs(p[1] - last[1]) >= keep:
            out.append([js_num3(js_round(p[0] * 1e3)), js_num3(js_round(p[1] * 1e3))])
            last = p
    if len(out) >= 3 and (out[0][0] != out[-1][0] or out[0][1] != out[-1][1]):
        out.append(out[0])
    return out


def simplify_geom(geom, keep):
    if not geom:
        return None
    def r3(v):
        return js_num3(js_round(v * 1e3))
    t = geom['type']
    if t == 'MultiPolygon':
        polys = []
        for poly in geom['coordinates']:
            rings = [simplify_ring(r, keep) for r in poly]
            rings = [r for r in rings if len(r) >= 4]
            if rings:
                polys.append(rings)
        return {'type': 'MultiPolygon', 'coordinates': polys} if polys else None
    if t == 'MultiLineString':
        lines = []
        for line in geom['coordinates']:
            l = [[r3(p[0]), r3(p[1])] for p in line]
            if len(l) >= 2:
                lines.append(l)
        return {'type': 'MultiLineString', 'coordinates': lines} if lines else None
    if t == 'MultiPoint':
        pts = [[r3(p[0]), r3(p[1])] for p in geom['coordinates']]
        return {'type': 'MultiPoint', 'coordinates': pts} if pts else None
    return None


def build_basemap():
    out = {}
    for layer, name, keep in BASemap_LAYERS:
        path = os.path.join(GIS, layer + '.geojson')
        if not os.path.exists(path):
            continue
        with open(path, encoding='utf-8') as f:
            raw = json.load(f)
        feats = []
        for ft in raw['features']:
            g = simplify_geom(ft.get('geometry'), keep)
            if not g:
                continue
            p = ft.get('properties') or {}
            feats.append({'type': 'Feature', 'geometry': g,
                          'properties': {'name': p.get('name_en'), 'rank': p.get('feature_rank')}})
        feats.sort(key=lambda f: (f['properties']['name'] or '',))
        out[name] = {'type': 'FeatureCollection', 'features': feats}
    return out


if __name__ == '__main__':
    src = os.path.join(DATA, 'Inhabitants-of-Toril.json')
    with open(src, encoding='utf-8') as f:
        raw = json.load(f)
    build_map_data(os.path.join(ROOT, '..', 'public', 'data', 'map'),
                   raw['characters'], raw['places'])
