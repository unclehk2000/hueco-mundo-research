"""End each hoisted block function (_islast_N, _isfirst_N, ...) with `true`, so its last if never sets the return type (CE10235)."""
import re, sys

def seal(src):
    L = src.split('\n')
    out, i = [], 0
    while i < len(L):
        out.append(L[i])
        if re.match(r'^_(?:is)?(?:first|last)_\d+\(\) =>\s*$', L[i]):
            j = i + 1
            body = []
            while j < len(L) and (L[j].startswith((' ', '\t')) or L[j].strip() == ''):
                body.append(L[j]); j += 1
            while body and body[-1].strip() == '':
                body.pop(); j -= 1
            out.extend(body)
            base = min(len(b) - len(b.lstrip()) for b in body if b.strip())
            top = [b for b in body if b.strip() and len(b) - len(b.lstrip()) == base]
            if top and not re.match(r'^\s*true\s*$', top[-1]):
                out.append(' ' * base + 'true')
            i = j
            continue
        i += 1
    return '\n'.join(out)

if __name__ == '__main__':
    for p in sys.argv[1:]:
        s = open(p, encoding='utf-8').read()
        open(p, 'w', encoding='utf-8').write(seal(s))
