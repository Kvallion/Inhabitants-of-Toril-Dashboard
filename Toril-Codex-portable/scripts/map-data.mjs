// scripts/portable/map-data.mjs
// Map data pipeline for the Toril dashboard (Node half of the byte-identical
// pair; build.py embeds the same algorithm in Python).
//
// Inputs:
//   data/Inhabitants-of-Toril.json  (characters + places, source of truth)
//   data/gis/layers/*.geojson        (Toril GIS export, batch 2026-12-18_2)
// Outputs (under OUT_DIR, must match build.py byte-for-byte):
//   map/places.json    one row per place with coordinates and the ids of the
//                      characters bound to it (present characters only, each
//                      bound to exactly one place)
//   map/characters.json  bound character id -> its place id
//   map/report.json   matching report (matched/auto/pending/ambiguous)
//   map/basemap-*.geojson  simplified derived basemap layers
//
// Principles:
//   - source JSON is NEVER rewritten; auto-matching results live only in the
//     derived map data (geo_match.status in the source stays as-is);
//   - coordinates are copied verbatim from GIS features (no reprojection);
//   - a place gets a point ONLY via a confirmed geo_match or a unique
//     unambiguous name match — never invented;
//   - character counting uses sets of character ids (unique characters).

import { readFile, writeFile, mkdir } from 'node:fs/promises'
import { readdir } from 'node:fs/promises'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

import { existsSync } from 'node:fs'
import { canonicalId } from './ids.mjs'
const here = dirname(fileURLToPath(import.meta.url))
const root = join(here, '..', '..')
// portable layout: <bundle>/scripts/map-data.mjs; dev: <repo>/scripts/portable/map-data.mjs
const DATA = existsSync(join(root, 'data', 'Inhabitants-of-Toril.json')) ? join(root, 'data') : join(here, '..', 'data')
const GIS = join(DATA, 'gis', 'layers')

// ---------- name normalization (must equal the Python twin) ----------
const CYR_FOLD = { ё: 'е', Ё: 'е' }
export function normalizeName(s) {
  if (typeof s !== 'string' || !s) return null
  let t = s.toLowerCase().replace(/[ёЁ]/g, 'е')
  t = t.normalize('NFKD').replace(/\p{M}/gu, '')
  t = t.replace(/[^a-z0-9а-я]+/g, ' ').trim().replace(/\s+/g, ' ')
  return t || null
}

// Layers used for name matching, with the kind hints they answer.
const MATCH_LAYERS = [
  { file: 'srf_civ_populated_places_pt', kinds: ['settlement', 'temporary_settlement', 'district'], scope: 'surface' },
  { file: 'srf_civ_important_sites_pt', kinds: ['important_site', 'natural_landmark'], scope: 'surface' },
  { file: 'srf_con_named_regions_pg', kinds: ['region'], scope: 'surface' },
  { file: 'srf_nat_land_regions_pg', kinds: ['landform', 'mountain_range', 'region'], scope: 'surface' },
  { file: 'srf_nat_lakes_pg', kinds: ['lake'], scope: 'surface' },
  { file: 'srf_nat_rivers_ln', kinds: ['river'], scope: 'surface' },
  { file: 'srf_nat_landmarks_pt', kinds: ['natural_landmark'], scope: 'surface' },
  { file: 'srf_nat_marine_regions_pg', kinds: ['marine_region'], scope: 'surface' },
  { file: 'srf_nat_ocean_pg', kinds: ['marine_region', 'region'], scope: 'surface' },
  { file: 'srf_nat_land_pg', kinds: ['island', 'region', 'landform'], scope: 'surface' },
  { file: 'srf_nat_land_cover_pg', kinds: [], scope: 'surface' },
  { file: 'srf_nat_lake_islands_pg', kinds: ['island'], scope: 'surface' },
  { file: 'srf_civ_pathways_ln', kinds: [], scope: 'surface' },
  { file: 'udk_civ_populated_places_pt', kinds: ['settlement', 'temporary_settlement'], scope: 'underdark' },
  { file: 'udk_civ_important_sites_pt', kinds: ['important_site'], scope: 'underdark' },
  { file: 'udk_con_named_regions_pg', kinds: ['region'], scope: 'underdark' },
  { file: 'udk_nat_domains_pg', kinds: ['region', 'landform'], scope: 'underdark' },
  { file: 'udk_nat_landforms_pg', kinds: ['landform'], scope: 'underdark' },
  { file: 'udk_nat_lakes_pg', kinds: ['lake'], scope: 'underdark' },
  { file: 'udk_nat_landmarks_pt', kinds: ['natural_landmark'], scope: 'underdark' },
]

const UNIMPORTANT_LAYERS = new Set(['srf_nat_land_pg'])

// ---------- GIS feature index ----------
async function loadLayerIndex() {
  const byName = new Map() // normName -> [{layer, uuid, feature, rank, visible}]
  const byUuid = new Map()
  for (const spec of MATCH_LAYERS) {
    let raw
    try { raw = JSON.parse(await readFile(join(GIS, spec.file + '.geojson'), 'utf8')) }
    catch { continue } // layer file absent in this export
    for (const ft of raw.features) {
      const p = ft.properties || {}
      const uuid = p.uuid
      if (!uuid) continue
      const visible = p.is_visible !== false
      const entry = { layer: spec.file, uuid, feature: ft, rank: p.feature_rank ?? null, visible, scope: spec.scope }
      byUuid.set(spec.file + '\u0000' + uuid, entry)
      const names = [p.name_en, ...(Array.isArray(p.name_alt_en_str) ? p.name_alt_en_str : [p.name_alt_en_str])]
      for (const nm of names) {
        const n = normalizeName(nm)
        if (!n || n === 'unnamed') continue
        if (!byName.has(n)) byName.set(n, [])
        byName.get(n).push(entry)
      }
      // dedupe: same feature reachable via several names/aliases
      for (const list of byName.values()) {
        const seenUuid = new Set()
        for (let i = list.length - 1; i >= 0; i--) {
          const k = list[i].layer + '\u0000' + list[i].uuid
          if (seenUuid.has(k)) list.splice(i, 1)
          else seenUuid.add(k)
        }
      }
    }
  }
  return { byName, byUuid }
}

// ---------- representative point of a feature ----------
function firstCoord(geom) {
  const walk = (node) => {
    if (!Array.isArray(node)) return null
    if (typeof node[0] === 'number' && typeof node[1] === 'number') return node
    for (const child of node) { const r = walk(child); if (r) return r }
    return null
  }
  return walk(geom.coordinates)
}

function ringBbox(ring) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity
  for (const pt of ring) {
    const x = pt[0], y = pt[1]
    if (x < x0) x0 = x; if (x > x1) x1 = x
    if (y < y0) y0 = y; if (y > y1) y1 = y
  }
  return [x0, y0, x1, y1]
}

/** Representative point: DMS centroid string parsed, else bbox center. */
export function representPoint(ft) {
  const p = ft.properties || {}
  let lon = null, lat = null
  const cen = p.geog_extent_centroid_fria
  if (typeof cen === 'string') {
    const m = cen.match(/(\d+)[°\s]+(\d+)[′\s]+(\d+(?:\.\d+)?)["″\s]*([NS])\s*(\d+)[°\s]+(\d+)[′\s]+(\d+(?:\.\d+)?)["″\s]*([EW])/i)
    if (m) {
      lat = (+m[1] + (+m[2]) / 60 + (+m[3]) / 3600) * (m[4].toUpperCase() === 'S' ? -1 : 1)
      lon = (+m[5] + (+m[6]) / 60 + (+m[7]) / 3600) * (m[8].toUpperCase() === 'W' ? -1 : 1)
    }
  }
  if (lon != null && lat != null) return [round6(lon), round6(lat)]
  if (Array.isArray(cen) && typeof cen[0] === 'number') { lon = cen[0]; lat = cen[1] }
  if (lon != null && lat != null) return [round6(lon), round6(lat)]
  // fallback: geometry walk for bbox center
  const c = firstCoord(ft.geometry)
  if (ft.geometry.type === 'MultiPoint' || ft.geometry.type === 'Point') {
    return c ? [round6(c[0]), round6(c[1])] : null
  }
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity
  const walkRings = (node) => {
    if (!Array.isArray(node)) return
    if (node.length && typeof node[0] === 'number') { const b = ringBbox(node); if (b) { if (b[0] < x0) x0 = b[0]; if (b[1] < y0) y0 = b[1]; if (b[2] > x1) x1 = b[2]; if (b[3] > y1) y1 = b[3] } return }
    for (const child of node) walkRings(child)
  }
  walkRings(ft.geometry.coordinates)
  if (x0 === Infinity) return null
  return [round6((x0 + x1) / 2), round6((y0 + y1) / 2)]
}

function extentBbox(ft) {
  const p = ft.properties || {}
  const b = p.geog_extent_bbox_fria
  if (b && typeof b === 'object' && !Array.isArray(b)
    && ['east', 'south', 'west', 'north'].every(k => typeof b[k] === 'number')) {
    return [round6(b.west), round6(b.south), round6(b.east), round6(b.north)]
  }
  if (Array.isArray(b) && b.length === 4 && typeof b[0] === 'number') return b.map(round6)
  return null
}

const round6 = (v) => Math.round(v * 1e6) / 1e6

// ---------- the pipeline ----------
export async function buildMapData({ outDir, characters, places, log = console.log }) {
  const gis = await loadLayerIndex()

  // 1) resolve each place to a GIS feature
  const resolved = new Map() // placeId -> {layer, uuid, lon, lat, bbox, method}
  const report = { matched: [], auto: [], pending: [], not_found: [], out_of_scope: [], ambiguous: [] }
  for (const pl of places) {
    const gm = pl.geo_match || {}
    if (gm.status === 'matched' && gm.feature_uuid && gm.layer_id) {
      const entry = gis.byUuid.get(gm.layer_id + '\u0000' + gm.feature_uuid)
      if (entry) {
        const pt = representPoint(entry.feature)
        if (pt) {
          resolved.set(pl.id, { layer: entry.layer, uuid: entry.uuid, lon: pt[0], lat: pt[1], bbox: extentBbox(entry.feature), method: 'confirmed', rank: entry.rank, visible: entry.visible })
          report.matched.push(pl.id)
          continue
        }
      }
      // confirmed match but the layer file is absent in this export
      report.pending.push({ id: pl.id, name: pl.name, reason: 'layer file missing from export' })
      continue
    }
    if (gm.status === 'out_of_scope') { report.out_of_scope.push(pl.id); continue }
    if (gm.status === 'not_found') { report.not_found.push(pl.id); continue }
    // pending / manual_review: try the safe auto-match by name
    const candNames = [pl.name, ...(pl.observed_names || [])].map(normalizeName).filter(Boolean)
    const uniq = [...new Set(candNames)]
    const hits = new Map() // uuid key -> entry (a feature hit via any name counts once)
    for (const n of uniq) {
      for (const hit of gis.byName.get(n) || []) hits.set(hit.uuid, hit)
    }
    if (hits.size === 0) { report.pending.push({ id: pl.id, name: pl.name, reason: 'no name candidates in GIS' }); continue }
    // kind/scope filters
    const scope = pl.scope_hint === 'underdark' ? 'underdark' : 'surface'
    const filtered = [...hits.values()].filter(h => h.scope === scope)
    const usable = filtered.length ? filtered : [...hits.values()]
    if (usable.length === 1 && !UNIMPORTANT_LAYERS.has(usable[0].layer)) {
      const h = usable[0]
      const pt = representPoint(h.feature)
      if (pt) {
        resolved.set(pl.id, { layer: h.layer, uuid: h.uuid, lon: pt[0], lat: pt[1], bbox: extentBbox(h.feature), method: 'auto_name', rank: h.rank, visible: h.visible })
        report.auto.push(pl.id)
        continue
      }
    }
    report.ambiguous.push({ id: pl.id, name: pl.name, candidates: usable.slice(0, 5).map(h => ({ layer: h.layer, name: h.feature.properties.name_en })) })
  }

  // 2) character binding. Only characters that are "present" (alive, undead
  //    or imprisoned) are counted, and each one is bound to exactly ONE
  //    place. The candidate fields are tried in a fixed order; inside a
  //    field the candidates are tried in order. A candidate place is
  //    suitable when its geo_match is confirmed and it has coordinates;
  //    otherwise its parent chain is walked. First suitable place wins.
  const placeById = new Map(places.map(p => [p.id, p]))
  const placesByName = new Map() // normalized name -> [place ids] in places order
  for (const pl of places) {
    for (const nm of [pl.name, ...(Array.isArray(pl.observed_names) ? pl.observed_names : [pl.observed_names])]) {
      const n = normalizeName(nm)
      if (!n || n === 'unnamed') continue
      if (!placesByName.has(n)) placesByName.set(n, [])
      const list = placesByName.get(n)
      if (!list.includes(pl.id)) list.push(pl.id)
    }
  }
  const isMatched = (pid) => {
    const pl = placeById.get(pid)
    return !!pl && (pl.geo_match || {}).status === 'matched' && resolved.has(pid)
  }
  const suitablePlace = (placeId) => {
    let pid = placeId
    const seen = new Set()
    while (pid && !seen.has(pid)) {
      seen.add(pid)
      const pl = placeById.get(pid)
      if (!pl) return null
      if (isMatched(pid)) return pid
      pid = pl.parent_place_id ?? null
    }
    return null
  }
  const pushUnique = (out, v) => { if (!out.includes(v)) out.push(v) }
  const candidatesForName = (name) => {
    const out = []
    if (typeof name !== 'string') return out
    const text = name.replace(/^[\s\uFEFF]+|[\s\uFEFF]+$/g, '')
    if (!text) return out
    if (placeById.has(text)) out.push(text)
    for (const pid of placesByName.get(normalizeName(text)) || []) pushUnique(out, pid)
    return out
  }
  const nameListParts = (text) => {
    // "Candlekeep, Sword Coast": the whole string first, then its parts.
    const whole = text.replace(/^[\s\uFEFF]+|[\s\uFEFF]+$/g, '')
    const parts = text.split(/[,;]/).map(s => s.replace(/^[\s\uFEFF]+|[\s\uFEFF]+$/g, '')).filter(Boolean)
    return [...new Set([whole, ...parts])].filter(Boolean)
  }
  const bindingSteps = (c) => {
    const steps = []
    const mll = c.most_likely_location
    if (mll && typeof mll === 'object' && typeof mll.place_id === 'string' && mll.place_id) steps.push(['most_likely_location', [mll.place_id]])
    const pbl = c.personal_base_location
    if (pbl && typeof pbl === 'object' && typeof pbl.nearest_smallest_map_location === 'string' && pbl.nearest_smallest_map_location) steps.push(['personal_base_location', [pbl.nearest_smallest_map_location]])
    if (typeof c.homeland === 'string') {
      const ids = []
      for (const nm of nameListParts(c.homeland)) for (const pid of candidatesForName(nm)) pushUnique(ids, pid)
      steps.push(['homeland', ids])
    }
    for (const field of ['important_locations', 'active_regions', 'locations']) {
      const ids = []
      if (Array.isArray(c[field])) for (const nm of c[field]) for (const pid of candidatesForName(nm)) pushUnique(ids, pid)
      steps.push([field, ids])
    }
    return steps
  }
  const PRESENT_STATUSES = new Set(['confirmed_alive', 'presumed_alive', 'undead', 'imprisoned'])
  const uniqueChars = new Map() // canonical id -> record (last occurrence wins, like build.mjs)
  for (const c of characters) {
    if (c?.processing_status !== 'processed') continue
    uniqueChars.set(canonicalId(c.id_name), c)
  }
  const present = [...uniqueChars.values()].filter(c => PRESENT_STATUSES.has(c.status))
  const bound = new Map() // canonical char id -> place id
  const bindingByField = {}
  for (const c of present) {
    const cid = canonicalId(c.id_name)
    for (const [field, candidateIds] of bindingSteps(c)) {
      const hit = candidateIds.map(suitablePlace).find((pid) => pid != null)
      if (hit != null) {
        bound.set(cid, hit)
        bindingByField[field] = (bindingByField[field] || 0) + 1
        break
      }
    }
  }
  const directChars = new Map() // place id -> [canonical char ids]
  for (const [cid, pid] of bound) {
    if (!directChars.has(pid)) directChars.set(pid, [])
    directChars.get(pid).push(cid)
  }

  // 4) emit places.json
  const placeRows = []
  for (const pl of places) {
    const r = resolved.get(pl.id)
    const ids = directChars.get(pl.id) || []
    const row = {
      id: pl.id,
      name: pl.name,
      aliases: (pl.observed_names || []).slice(0, 8),
      kind: pl.kind_hint ?? null,
      scope: pl.scope_hint ?? null,
      parent: pl.parent_place_id ?? null,
      chars: ids.length,
      charIds: [...ids].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0)),
    }
    if (r) {
      row.layer = r.layer
      row.uuid = r.uuid
      row.lon = r.lon
      row.lat = r.lat
      row.bbox = r.bbox
      row.method = r.method
      row.rank = r.rank
      row.visible = r.visible !== false
    } else {
      row.unresolved = true
    }
    placeRows.push(row)
  }
  placeRows.sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))

  // 5) emit characters.json: bound character -> its single place id
  const charRows = {}
  for (const cid of [...bound.keys()].sort()) charRows[cid] = bound.get(cid)

  // 6) basemap derivation (simplified GeoJSON, 3-decimal coordinates)
  const basemap = await buildBasemap()

  // 7) write everything
  await mkdir(outDir, { recursive: true })
  await writeFile(join(outDir, 'places.json'), JSON.stringify(placeRows) + '\n')
  await writeFile(join(outDir, 'characters.json'), JSON.stringify(charRows) + '\n')
  await writeFile(join(outDir, 'report.json'), JSON.stringify({
    totalPlaces: places.length,
    confirmed: report.matched.length,
    autoMatched: report.auto.length,
    unresolved: report.pending.length,
    notFound: report.not_found.length,
    outOfScope: report.out_of_scope.length,
    ambiguous: report.ambiguous.length,
    presentChars: present.length,
    charsOnMap: bound.size,
    bindingByField,
    ambiguousDetails: report.ambiguous,
    pendingSample: report.pending.slice(0, 30),
  }, null, 2) + '\n')
  for (const [name, fc] of Object.entries(basemap)) {
    await writeFile(join(outDir, 'basemap-' + name + '.geojson'), JSON.stringify(fc) + '\n')
  }
  log(`map data: ${placeRows.length} places (${report.matched.length} confirmed, ${report.auto.length} auto, ${report.pending.length + report.not_found.length + report.out_of_scope.length + report.ambiguous.length} unresolved), ${bound.size} of ${present.length} present characters bound`)
  return { placeRows, charRows, report }
}

// ---------- basemap ----------
const BASemap_LAYERS = [
  { file: 'coastlines_pg', out: 'coastline', keep: 0.08 },
  { file: 'srf_nat_ocean_pg', out: 'ocean', keep: 0.15 },
  { file: 'srf_nat_land_pg', out: 'land', keep: 0.08 },
  { file: 'srf_nat_lakes_pg', out: 'lakes', keep: 0.06 },
  { file: 'srf_nat_rivers_ln', out: 'rivers', keep: 0.045 },
  { file: 'srf_con_named_regions_pg', out: 'regions', keep: 0.1 },
  { file: 'srf_nat_land_regions_pg', out: 'landregions', keep: 0.12 },
]

function simplifyRing(ring, keep) {
  const out = []
  let last = null
  for (const p of ring) {
    if (last === null || Math.abs(p[0] - last[0]) + Math.abs(p[1] - last[1]) >= keep) {
      out.push([Math.round(p[0] * 1e3) / 1e3, Math.round(p[1] * 1e3) / 1e3])
      last = p
    }
  }
  if (out.length >= 3 && (out[0][0] !== out[out.length - 1][0] || out[0][1] !== out[out.length - 1][1])) out.push(out[0])
  return out
}

function simplifyGeom(geom, keep) {
  if (!geom) return null
  const r3 = (v) => Math.round(v * 1e3) / 1e3
  switch (geom.type) {
    case 'MultiPolygon': {
      const polys = []
      for (const poly of geom.coordinates) {
        const rings = poly.map(r => simplifyRing(r, keep)).filter(r => r.length >= 4)
        if (rings.length) polys.push(rings)
      }
      return polys.length ? { type: 'MultiPolygon', coordinates: polys } : null
    }
    case 'MultiLineString': {
      const lines = []
      for (const line of geom.coordinates) {
        const l = line.map(p => [r3(p[0]), r3(p[1])])
        if (l.length >= 2) lines.push(l)
      }
      return lines.length ? { type: 'MultiLineString', coordinates: lines } : null
    }
    case 'MultiPoint': {
      const pts = geom.coordinates.map(p => [r3(p[0]), r3(p[1])])
      return pts.length ? { type: 'MultiPoint', coordinates: pts } : null
    }
    default: return null
  }
}

async function buildBasemap() {
  const out = {}
  for (const spec of BASemap_LAYERS) {
    let raw
    try { raw = JSON.parse(await readFile(join(GIS, spec.file + '.geojson'), 'utf8')) }
    catch { continue }
    const feats = []
    for (const ft of raw.features) {
      const g = simplifyGeom(ft.geometry, spec.keep)
      if (!g) continue
      const p = ft.properties || {}
      const props = { name: p.name_en ?? null, rank: p.feature_rank ?? null }
      feats.push({ type: 'Feature', geometry: g, properties: props })
    }
    feats.sort((a, b) => {
      const an = a.properties.name ?? '', bn = b.properties.name ?? ''
      return an < bn ? -1 : an > bn ? 1 : 0
    })
    out[spec.out] = { type: 'FeatureCollection', features: feats }
  }
  return out
}

// Standalone run (for testing): node scripts/portable/map-data.mjs
if (process.argv[1] && process.argv[1].endsWith('map-data.mjs')) {
  const raw = JSON.parse(await readFile(join(DATA, 'Inhabitants-of-Toril.json'), 'utf8'))
  await buildMapData({ outDir: join(root, 'public', 'data', 'map'), characters: raw.characters, places: raw.places })
}
