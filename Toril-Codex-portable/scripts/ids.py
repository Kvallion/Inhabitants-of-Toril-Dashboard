"""Canonical record ids (Python twin of ids.mjs; see that file for the rules)."""
import re

UNSAFE = set(['~', '/', '\\', '%', '?', '#', ':', '*', '"', '<', '>', '|'])
_BAD_ESCAPE = re.compile(r'%(?![0-9a-fA-F]{2})')


def _safe_decode(s):
    """decodeURIComponent twin: keep the value when the escapes are malformed."""
    if '%' not in s:
        return s
    if _BAD_ESCAPE.search(s):
        return s
    b = bytearray()
    i = 0
    while i < len(s):
        if s[i] == '%':
            b.append(int(s[i + 1:i + 3], 16))
            i += 3
        else:
            b.extend(s[i].encode('utf-8'))
            i += 1
    try:
        return b.decode('utf-8')
    except UnicodeDecodeError:
        return s


def canonical_id(id_name):
    s = _safe_decode('' if id_name is None else str(id_name))
    out = []
    for ch in s:
        if ch in UNSAFE:
            out.append('~%02X' % ord(ch))
        else:
            out.append(ch)
    return ''.join(out)
