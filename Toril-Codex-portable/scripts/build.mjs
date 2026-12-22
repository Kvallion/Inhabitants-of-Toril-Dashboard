// scripts/split-characters.mjs
// Reads the attached source JSON (data/Inhabitants-of-Toril.json) and writes
// public/data/index.json (light rows for processed characters only),
// public/data/records/<id_name>.json (full records), and i18n dictionaries.
// Rebuilds the precomputed search haystack for each processed character.
import { cp, mkdir, writeFile, readFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

// Runs from <portable>/scripts/: the package root is one level up.
const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const SOURCE = join(root, 'data', 'Inhabitants-of-Toril.json')
const OUT = join(root, 'dist', 'data')
const RECORDS = join(OUT, 'records')
const I18N = join(root, 'data', 'i18n')
const I18N_OUT = () => join(OUT, 'i18n')

// Paths whose values feed the search haystack (lower-cased in the row).
const HAYSTACK_PATHS = [
  'name', 'aliases', 'race', 'subrace', 'gender', 'narrative_role', 'homeland',
  'locations', 'important_locations', 'active_regions', 'deities', 'classes',
  'professions', 'factions', 'affiliations', 'entity_description', 'story_summary',
]

// Proper nouns: a Cyrillic query also matches the Latin transliteration of
// these paths (names, places, deities, factions, affiliations).
const TRANSLIT_PATHS = [
  'name', 'aliases', 'homeland', 'locations', 'important_locations',
  'active_regions', 'deities', 'factions', 'affiliations', 'planes_visited',
]

const ALIGNMENT_MAP = new Map(
  [
    ['lg', 'LG'], ['lawful good', 'LG'], ['законно добрый', 'LG'],
    ['ng', 'NG'], ['neutral good', 'NG'], ['нейтрально добрый', 'NG'],
    ['cg', 'CG'], ['chaotic good', 'CG'], ['хаотично добрый', 'CG'],
    ['ln', 'LN'], ['lawful neutral', 'LN'], ['законно нейтральный', 'LN'],
    ['n', 'N'], ['true neutral', 'N'], ['нейтральный', 'N'],
    ['cn', 'CN'], ['chaotic neutral', 'CN'], ['хаотично нейтральный', 'CN'],
    ['le', 'LE'], ['lawful evil', 'LE'], ['законно злой', 'LE'],
    ['ne', 'NE'], ['neutral evil', 'NE'], ['нейтрально злой', 'NE'],
    ['ce', 'CE'], ['chaotic evil', 'CE'], ['хаотично злой', 'CE'],
  ].map(([k, v]) => [k, v]),
)

/** Map an actual_alignment string to one of nine cells; null if unmappable. */
export function alignmentKey(value) {
  if (typeof value !== 'string') return null
  return ALIGNMENT_MAP.get(value.trim().toLowerCase()) ?? null
}

/** Latin transliteration of Cyrillic text, for the search index. */
function translit(text) {
  if (!text) return ''
  let out = ''
  for (const ch of text.toLowerCase()) {
    out += TRANSLIT_MAP[ch] ?? ch
  }
  return out
}

const TRANSLIT_MAP = {
  'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e',
  'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
  'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
  'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch', 'ъ': '',
  'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
}

/** Build the search haystack for one record. */
function buildHaystack(record, prose) {
  const parts = []
  for (const path of HAYSTACK_PATHS) {
    const value = record[path]
    if (value == null) continue
    if (Array.isArray(value)) parts.push(...value.map(String))
    else parts.push(String(value))
  }
  // Russian prose overlay for those paths, when present.
  const overlay = prose?.[record.id_name] ?? {}
  for (const path of HAYSTACK_PATHS) {
    const t = overlay?.[path]
    if (typeof t === 'string' && t) parts.push(t)
  }
  const flat = parts.filter(Boolean).join('\n').toLowerCase()
  // Normalized form: casefold + ё→е + strip combining marks.
  const norm = flat.normalize('NFKD').replace(/\p{M}/gu, '').replace(/ё/g, 'е')
  // Transliteration covers only proper nouns.
  const np = []
  for (const path of TRANSLIT_PATHS) {
    const value = record[path]
    if (value == null) continue
    if (Array.isArray(value)) np.push(...value.map(String))
    else np.push(String(value))
  }
  const tr = translit(np.join('\n'))
  return {
    plain: norm,
    translit: tr,
    words: norm.split(/[^\p{L}\p{N}]+/u).filter(Boolean),
    translitWords: tr.split(/[^\p{L}\p{N}]+/u).filter(Boolean),
  }
}

/** One light index row per processed character. */
function buildRow(record, prose) {
  const hay = buildHaystack(record, prose)
  return {
    id: record.id_name,
    name: record.name,
    aliases: record.aliases ?? [],
    race: record.race ?? null,
    gender: record.gender ?? null,
    narrativeRole: record.narrative_role ?? null,
    status: record.status ?? null,
    homeland: record.homeland ?? null,
    powerTier: record.power_tier ?? null,
    domination: record.domination_level ?? null,
    wealth: record.wealth_level ?? null,
    source: record.source_type ?? null,
    spellcaster: record.is_spellcaster == null ? null : record.is_spellcaster === true,
    alignmentKey: alignmentKey(record.actual_alignment),
    birthMin: record.birth_year_min ?? null,
    birthMax: record.birth_year_max ?? null,
    lastAlive: record.last_confirmed_alive_dr ?? null,
    search: { plain: hay.plain, translit: hay.translit, words: hay.words, translitWords: hay.translitWords },
  }
}

async function main() {
  const raw = JSON.parse(await readFile(SOURCE, 'utf8'))
  const characters = raw.characters ?? raw
  if (!Array.isArray(characters)) throw new Error('Unexpected source shape')
  const processed = characters.filter((r) => r?.processing_status === 'processed')
  console.log(`Source: ${characters.length} records, ${processed.length} processed`)

  const prosePath = join(I18N, 'prose.ru.json')
  let prose = {}
  try { prose = JSON.parse(await readFile(prosePath, 'utf8')) } catch { prose = {} }

  await mkdir(RECORDS, { recursive: true })
  await mkdir(I18N, { recursive: true })

  const rows = []
  let written = 0
  for (const record of processed) {
    // Decoded id as the file name: servers decode the request URL before
    // looking it up, so the file must be named the way the URL reads after
    // decoding (A'lai_Aivenmore.json, not A%27lai_Aivenmore.json).
    const fileName = `${decodeURIComponent(record.id_name)}.json`
    await writeFile(join(RECORDS, fileName), JSON.stringify(record) + '\n')
    written++
    rows.push(buildRow(record, prose))
  }
  // Stable order: codepoint sort by name, then id. Matches the portable
  // build.py exactly, so node and python produce byte-identical output.
  rows.sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))
  await writeFile(join(OUT, 'index.json'), JSON.stringify(rows) + '\n')

  await cp(join(I18N, 'prose.ru.json'), join(I18N_OUT(), 'prose.ru.json'))
  const ui = JSON.parse(await readFile(join(dirname(fileURLToPath(import.meta.url)), 'build-ui.json'), 'utf8'))
  await writeFile(join(I18N_OUT(), 'ui.ru.json'), JSON.stringify(ui.ru, null, 2) + '\n')
  await writeFile(join(I18N_OUT(), 'ui.en.json'), JSON.stringify(ui.en, null, 2) + '\n')
  console.log(`Wrote index.json (${rows.length} rows), ${written} record files, i18n dictionaries`)
}

main().catch((err) => { console.error(err); process.exit(1) })
