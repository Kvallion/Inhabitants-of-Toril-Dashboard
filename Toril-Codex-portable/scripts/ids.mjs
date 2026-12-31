// Canonical record ids shared by the Node builders (the Python twin is ids.py).
//
// id_name in the source JSON is not safe as a file name or a URL segment:
// it may be percent-encoded ("A%27lai_Aivenmore") or contain "/" (a
// Baldur's Gate III cut-content character). The canonical id decodes the
// value and escapes every character that cannot live flat in a file name
// or URL path segment as "~" + two uppercase hex digits, so each record
// maps to exactly one flat file: records/<canonical id>.json.

const UNSAFE = new Set(['~', '/', '\\', '%', '?', '#', ':', '*', '"', '<', '>', '|'])

/** decodeURIComponent, keeping the value when the escapes are malformed. */
function safeDecode(s) {
  try { return decodeURIComponent(s) } catch { return s }
}

export function canonicalId(idName) {
  const s = safeDecode(String(idName ?? ''))
  let out = ''
  for (const ch of s) {
    if (UNSAFE.has(ch)) out += '~' + ch.codePointAt(0).toString(16).toUpperCase().padStart(2, '0')
    else out += ch
  }
  return out
}
