"""Input alignment (TradingView, Oct 2026, warning CW10026): on an inline row only the first input may carry a title.
  python3 fix_inline.py file.pine [...]        rewrites in place, prints what it changed
A later titled input on the row: a checkbox (input.bool) moves to its own line, since a box needs its own label; any other
input gives its title to the row's first title ("Width · gap") and keeps "" itself."""
import re, sys

CALL = re.compile(r'\binput\.(\w+)\(')


def args_span(s, i):
    """index just past the call's closing parenthesis, starting at the opening one"""
    d, j, q = 0, i, None
    while j < len(s):
        ch = s[j]
        if q:
            if ch == '\\':
                j += 2; continue
            if ch == q:
                q = None
        elif ch in '"\'':
            q = ch
        elif ch == '(':
            d += 1
        elif ch == ')':
            d -= 1
            if d == 0:
                return j + 1
        j += 1
    return -1


def split_top(a):
    out, d, q, cur = [], 0, None, ''
    i = 0
    while i < len(a):
        ch = a[i]
        if q:
            cur += ch
            if ch == '\\':
                cur += a[i + 1]; i += 2; continue
            if ch == q:
                q = None
        elif ch in '"\'':
            q = ch; cur += ch
        elif ch in '([':
            d += 1; cur += ch
        elif ch in ')]':
            d -= 1; cur += ch
        elif ch == ',' and d == 0:
            out.append(cur); cur = ''
        else:
            cur += ch
        i += 1
    if cur.strip():
        out.append(cur)
    return out


def fix(src):
    calls = []
    for m in CALL.finditer(src):
        ln_start = src.rfind('\n', 0, m.start()) + 1
        if src[ln_start:m.start()].lstrip().startswith('//'):
            continue
        o = m.end() - 1
        e = args_span(src, o)
        parts = split_top(src[o + 1:e - 1])
        kw = {}
        pos = []
        for idx, p in enumerate(parts):
            mm = re.match(r'\s*(\w+)\s*=(?!=)\s*(.*)$', p, re.S)
            if mm:
                kw[mm.group(1)] = (idx, mm.group(2).strip())
            else:
                pos.append((idx, p.strip()))
        if 'inline' not in kw:
            continue
        # title: second positional (input.<x>(defval, title, ...)) or title=
        t_idx = kw['title'][0] if 'title' in kw else (pos[1][0] if len(pos) > 1 else None)
        title = kw['title'][1] if 'title' in kw else (pos[1][1] if len(pos) > 1 else '""')
        grp = kw['group'][1] if 'group' in kw else ''
        calls.append(dict(kind=m.group(1), o=o, e=e, parts=parts, t_idx=t_idx, title=title, row=(grp, kw['inline'][1]),
                          inl=kw['inline'][0]))
    rows = {}
    for c in calls:
        rows.setdefault(c['row'], []).append(c)
    edits = []  # (start, end, new) on the argument text
    log = []
    for key, cs in rows.items():
        if len(cs) < 2:
            continue
        first = cs[0]
        add = []
        for c in cs[1:]:
            if c['title'] in ('""', "''") or c['t_idx'] is None:
                continue
            if c['kind'] == 'bool':
                parts = [p for k, p in enumerate(c['parts']) if k != c['inl']]
                edits.append((c, parts))
                log.append('own line: %s' % c['title'])
            else:
                t = c['title'].strip('"')
                add.append(t)
                parts = list(c['parts'])
                lead = re.match(r'\s*', parts[c['t_idx']]).group(0)
                if parts[c['t_idx']].lstrip().startswith('title'):
                    parts[c['t_idx']] = lead + 'title = ""'
                else:
                    parts[c['t_idx']] = lead + '""'
                edits.append((c, parts))
        if add and first['t_idx'] is not None and first['title'] not in ('""', "''"):
            ft = first['title'].strip('"')
            new = ft
            for a in add:
                new += (' ' + a) if a.startswith(('and ', 'to ', 'for ', '(')) or a in ('on', 'from', 'to', 'by') else ' · ' + a
            parts = list(first['parts'])
            lead = re.match(r'\s*', parts[first['t_idx']]).group(0)
            parts[first['t_idx']] = lead + ('title = "%s"' % new if parts[first['t_idx']].lstrip().startswith('title') else '"%s"' % new)
            edits.append((first, parts))
            log.append('row title: %s' % new)
    # apply from the end
    seen = {}
    for c, parts in edits:
        seen[c['o']] = (c, parts)   # a call edited twice keeps the last full parts list (first: title; later: own)
    out = src
    for o in sorted(seen, reverse=True):
        c, parts = seen[o]
        out = out[:c['o'] + 1] + ','.join(parts) + out[c['e'] - 1:]
    return out, log


def drop_lone(src):
    """an inline row left with one input (its partners moved to their own lines) loses the inline argument"""
    rows = {}
    for m in CALL.finditer(src):
        ln_start = src.rfind('\n', 0, m.start()) + 1
        if src[ln_start:m.start()].lstrip().startswith('//'):
            continue
        o = m.end() - 1
        e = args_span(src, o)
        a = src[o + 1:e - 1]
        mi = re.search(r'(?<![\w])inline\s*=\s*"([^"]*)"', a)
        mg = re.search(r'(?<![\w])group\s*=\s*(\w+|"[^"]*")', a)
        if mi:
            rows.setdefault((mg.group(1) if mg else '', mi.group(1)), []).append((o, e))
    out = src
    n = 0
    for k, cs in sorted(rows.items(), key=lambda kv: -kv[1][0][0]):
        if len(cs) == 1:
            o, e = cs[0]
            parts = split_top(out[o + 1:e - 1])
            parts = [p for p in parts if not re.match(r'\s*inline\s*=', p)]
            out = out[:o + 1] + ','.join(parts) + out[e - 1:]
            n += 1
    return out, n


if __name__ == '__main__':
    for p in sys.argv[1:]:
        s = open(p, encoding='utf-8').read()
        t, log = fix(s)
        t, n = drop_lone(t)
        log += ['lone inline dropped'] * n
        open(p, 'w', encoding='utf-8').write(t)
        print(p, len(log), 'changes')
        for l in log:
            print('   ', l)
