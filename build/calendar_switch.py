"""After HM_Calendar is published: point the calendar scripts at it instead of their own copies of the dates (A2).
  python3 calendar_switch.py in_dir out_dir [version]
Replaces S_FOMC / S_CPI / S_NFP / S_PPI with the library's, LAST_DATE with cal.LAST_DATE, and the multiplier table with
cal.mult(). The HM libraries keep their generated copies (pine2lib does not carry imports); rebuild them from the switched
standalone files only once pine2lib learns imports."""
import re, sys, os
FILES = ['Gran_Rey_Cero', 'Desgarron', 'Vizard', 'Hollow', 'Benihime_v3', 'Rikugan']

def switch(t, ver):
    for n in ('S_FOMC', 'S_CPI', 'S_NFP', 'S_PPI'):
        t = re.sub(r'^(%s\s*=\s*)"[^"]*"(?:\n\s+\+ "[^"]*")*' % n, r'\1cal.%s' % n, t, flags=re.M)
    t = re.sub(r'^LAST_DATE = \d+', 'LAST_DATE = cal.LAST_DATE', t, flags=re.M)
    t = t.replace('rbMult(int ty) => ty == 1 ? 1.16 : ty == 2 ? 1.14 : ty == 3 ? 1.29 : ty == 4 ? 0.91 : ty == 6 ? 0.97 : 1.0', 'rbMult(int ty) => cal.mult(ty)')
    t = re.sub(r'^(indicator\(.*\))$', r'\1\n\nimport Unclehk2000/HM_Calendar/%s as cal' % ver, t, count=1, flags=re.M)
    return t

if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    ver = sys.argv[3] if len(sys.argv) > 3 else '1'
    os.makedirs(dst, exist_ok=True)
    for f in FILES:
        p = os.path.join(src, f + '.pine')
        t = switch(open(p, encoding='utf-8').read(), ver)
        open(os.path.join(dst, f + '.pine'), 'w', encoding='utf-8').write(t)
        print(f, t.count('cal.'))
