import re, glob, sys

SKIP_PATTERNS = [
    'self.tr',
    'QMessageBox',
    'print(',
    'logger',
    'logging',
    '# ',
    '#\t',
    '"""',
    "'''",
]

found = []
for f in glob.glob('src/gui/**/*.py', recursive=True):
    for i, l in enumerate(open(f, encoding='utf-8').readlines(), 1):
        if not re.search(r'[\u4e00-\u9fff]', l):
            continue
        s = l.rstrip()
        stripped = s.strip()
        if not stripped or stripped.startswith('#'):
            continue
        if stripped.startswith('"""') or stripped.startswith("'''"):
            continue
        if any(p in stripped for p in SKIP_PATTERNS):
            continue
        found.append((f, i, stripped[:120]))

for f, i, s in found:
    print(f'{f}:L{i}: {s}')
print(f'\n=== TOTAL: {len(found)} ===')
