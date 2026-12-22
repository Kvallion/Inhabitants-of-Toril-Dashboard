#!/usr/bin/env python3
"""Toril Codex portable data builder (python).

Byte-identical twin of build.mjs: reads data/Inhabitants-of-Toril.json +
data/i18n/*.json and regenerates dist/data. Used automatically when node
is not installed; `node scripts/build.mjs` gives the same output.

Determinism notes (matching build.mjs exactly):
  - index rows sorted by (name, id) with Python codepoint comparison, which
    equals JS `<`/`>` on strings (both compare UTF-16 code units; our ids
    and names are BMP-only).
  - JSON dumps: ensure_ascii=False (matches JS JSON.stringify), compact
    separators, keys kept in insertion order (same literal order as JS).
  - NFKD normalization and combining-mark strip replicate the JS \\p{M} path.
"""
import json
import os
import re
import shutil
import sys
import unicodedata
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, 'data', 'Inhabitants-of-Toril.json')
I18N_SRC = os.path.join(ROOT, 'data', 'i18n')
OUT = os.path.join(ROOT, 'dist', 'data')
RECORDS = os.path.join(OUT, 'records')
I18N_OUT = os.path.join(OUT, 'i18n')

HAYSTACK_PATHS = [
    'name', 'aliases', 'race', 'subrace', 'gender', 'narrative_role', 'homeland',
    'locations', 'important_locations', 'active_regions', 'deities', 'classes',
    'professions', 'factions', 'affiliations', 'entity_description', 'story_summary',
]

TRANSLIT_PATHS = [
    'name', 'aliases', 'homeland', 'locations', 'important_locations',
    'active_regions', 'deities', 'factions', 'affiliations', 'planes_visited',
]

TRANSLIT_MAP = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e',
    'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch', 'ъ': '',
    'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
}

ALIGNMENT_MAP = dict([
    ('lg', 'LG'), ('lawful good', 'LG'), ('законно добрый', 'LG'),
    ('ng', 'NG'), ('neutral good', 'NG'), ('нейтрально добрый', 'NG'),
    ('cg', 'CG'), ('chaotic good', 'CG'), ('хаотично добрый', 'CG'),
    ('ln', 'LN'), ('lawful neutral', 'LN'), ('законно нейтральный', 'LN'),
    ('n', 'N'), ('true neutral', 'N'), ('нейтральный', 'N'),
    ('cn', 'CN'), ('chaotic neutral', 'CN'), ('хаотично нейтральный', 'CN'),
    ('le', 'LE'), ('lawful evil', 'LE'), ('законно злой', 'LE'),
    ('ne', 'NE'), ('neutral evil', 'NE'), ('нейтрально злой', 'NE'),
    ('ce', 'CE'), ('chaotic evil', 'CE'), ('хаотично злой', 'CE'),
])

# JS: [^\p{L}\p{N}]+ — letters/digits are word chars, underscore is NOT.
# Python re: \w = letters+digits+underscore, so the exact twin is [\W_]+.
WORD_RE = re.compile(r'[\W_]+', re.UNICODE)


def alignment_key(value):
    if not isinstance(value, str):
        return None
    return ALIGNMENT_MAP.get(value.strip().lower())


def translit(text):
    if not text:
        return ''
    return ''.join(TRANSLIT_MAP.get(ch, ch) for ch in text.lower())


def js_stringify(value):
    """json.dumps matching JS JSON.stringify: compact, non-ASCII kept raw."""
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def strip_marks(s):
    """NFKD + remove combining marks, matching the JS \\p{M} strip."""
    nfkd = unicodedata.normalize('NFKD', s)
    return ''.join(ch for ch in nfkd if not unicodedata.combining(ch))


def words(s):
    return [w for w in WORD_RE.split(s) if w]


def build_haystack(record, prose):
    parts = []
    for path in HAYSTACK_PATHS:
        value = record.get(path)
        if value is None:
            continue
        if isinstance(value, list):
            parts.extend(str(v) for v in value)
        else:
            parts.append(str(value))
    overlay = (prose or {}).get(record.get('id_name')) or {}
    for path in HAYSTACK_PATHS:
        t = overlay.get(path)
        if isinstance(t, str) and t:
            parts.append(t)
    flat = '\n'.join(p for p in parts if p).lower()
    norm = strip_marks(flat.replace('ё', 'е'))
    np_ = []
    for path in TRANSLIT_PATHS:
        value = record.get(path)
        if value is None:
            continue
        if isinstance(value, list):
            np_.extend(str(v) for v in value)
        else:
            np_.append(str(value))
    tr = translit('\n'.join(np_))
    return {
        'plain': norm,
        'translit': tr,
        'words': words(norm),
        'translitWords': words(tr),
    }


def build_row(record, prose):
    hay = build_haystack(record, prose)
    return {
        'id': record.get('id_name'),
        'name': record.get('name'),
        'aliases': record.get('aliases') or [],
        'race': record.get('race'),
        'gender': record.get('gender'),
        'narrativeRole': record.get('narrative_role'),
        'status': record.get('status'),
        'homeland': record.get('homeland'),
        'powerTier': record.get('power_tier'),
        'domination': record.get('domination_level'),
        'wealth': record.get('wealth_level'),
        'source': record.get('source_type'),
        'spellcaster': (None if record.get('is_spellcaster') is None
                        else record.get('is_spellcaster') is True),
        'alignmentKey': alignment_key(record.get('actual_alignment')),
        'birthMin': record.get('birth_year_min'),
        'birthMax': record.get('birth_year_max'),
        'lastAlive': record.get('last_confirmed_alive_dr'),
        'search': hay,
    }


def main():
    with open(SOURCE, encoding='utf-8') as f:
        raw = json.load(f)
    characters = raw.get('characters', raw) if isinstance(raw, dict) else raw
    if not isinstance(characters, list):
        print('Unexpected source shape', file=sys.stderr)
        sys.exit(1)
    processed = [r for r in characters if (r or {}).get('processing_status') == 'processed']

    with open(os.path.join(I18N_SRC, 'prose.ru.json'), encoding='utf-8') as f:
        prose = json.load(f)

    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           'build-ui.json'), encoding='utf-8') as f:
        ui = json.load(f)

    # Clean slate: records removed from the JSON must not linger in dist.
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(RECORDS, exist_ok=True)
    os.makedirs(I18N_OUT, exist_ok=True)

    rows = []
    written = 0
    for record in processed:
        # Decoded id as the file name: servers decode the request URL before
        # looking it up (A'lai_Aivenmore.json, not A%27lai_Aivenmore.json).
        file_name = f"{urllib.parse.unquote(record['id_name'])}.json"
        with open(os.path.join(RECORDS, file_name), 'w', encoding='utf-8') as f:
            f.write(js_stringify(record) + '\n')
        written += 1
        rows.append(build_row(record, prose))

    # Stable order: codepoint (name, id) — same as build.mjs.
    rows.sort(key=lambda r: (r['name'], r['id']))
    with open(os.path.join(OUT, 'index.json'), 'w', encoding='utf-8') as f:
        f.write(js_stringify(rows) + '\n')

    # i18n: prose copied verbatim (user-editable source); UI dicts pretty.
    shutil.copyfile(os.path.join(I18N_SRC, 'prose.ru.json'),
                    os.path.join(I18N_OUT, 'prose.ru.json'))
    with open(os.path.join(I18N_OUT, 'ui.ru.json'), 'w', encoding='utf-8') as f:
        f.write(json.dumps(ui['ru'], ensure_ascii=False, indent=2) + '\n')
    with open(os.path.join(I18N_OUT, 'ui.en.json'), 'w', encoding='utf-8') as f:
        f.write(json.dumps(ui['en'], ensure_ascii=False, indent=2) + '\n')

    ids = {r.get('id_name') for r in processed}
    stale = [k for k in prose if k not in ids]
    print(f"Source: {len(characters)} records, {len(processed)} processed")
    print(f"Wrote index.json ({len(rows)} rows), {written} record files, i18n")
    if stale:
        print(f"Note: prose.ru.json has {len(stale)} entries for ids no longer in the source")


if __name__ == '__main__':
    main()
