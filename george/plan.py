"""Pick the next render jobs: up to 20 units of pending items, books in queue order."""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

def assets(tag):
    r = subprocess.run(['gh', 'release', 'view', tag, '--repo', REPO, '--json', 'assets'], capture_output=True, text=True)
    if r.returncode: return []
    return [a['name'] for a in json.loads(r.stdout)['assets']]

for tag, title in [(PARTS_TAG, 'George audiobook parts (temporary)'), (AUDIO_TAG, 'George audiobooks')]:
    if subprocess.run(['gh', 'release', 'view', tag, '--repo', REPO], capture_output=True).returncode:
        subprocess.run(['gh', 'release', 'create', tag, '--repo', REPO, '--title', title, '--notes', 'Press Reader narration, read by George. Public domain texts.'], check=True)
done = set(a[:-4] for a in assets(AUDIO_TAG) if a.endswith('.m4b'))
parts = [p for p in map(parse_part, assets(PARTS_TAG)) if p]
queue = [l.strip() for l in open(os.path.join(os.path.dirname(__file__), 'queue.txt')) if l.strip()]
cat = catalog(); units = []
for bid in queue:
    if len(units) >= 20: break
    if bid in done or bid not in cat: continue
    try: its = items(load_book(bid), cat[bid])
    except Exception as e: print('skip', bid, e); continue
    have = set()
    for b, a, z in parts:
        if b == bid: have.update(range(a, z + 1))
    pend = [i for i in range(len(its)) if i not in have]
    k = 0
    while k < len(pend) and len(units) < 20:
        a = pend[k]; s = est(its[a]); z = a; k += 1
        while k < len(pend) and pend[k] == z + 1 and s + est(its[pend[k]]) <= UNIT_MAX:
            z = pend[k]; s += est(its[z]); k += 1
        units.append(f'{bid}:{a}:{z}'); print('unit', bid, a, z, round(s / 3600, 2), 'h')
with open(os.environ.get('GITHUB_OUTPUT', '/dev/stdout'), 'a') as f:
    f.write('units=' + json.dumps(units) + '\n'); f.write('any=' + ('yes' if units else 'no') + '\n')
