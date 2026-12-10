"""Join finished parts into one chaptered .m4b per book, publish it, update george.json for the app."""
import sys, os, json, subprocess, tarfile, glob, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
def assets(tag):
    r = subprocess.run(['gh', 'release', 'view', tag, '--repo', REPO, '--json', 'assets'], capture_output=True, text=True)
    return [] if r.returncode else [x['name'] for x in json.loads(r.stdout)['assets']]
dur = lambda p: float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p], capture_output=True, text=True).stdout.strip())
e = lambda s: re.sub(r'([=;#\\\n])', r'\\\1', s)
done = set(x[:-4] for x in assets(AUDIO_TAG) if x.endswith('.m4b'))
pa = assets(PARTS_TAG); parts = {}
for n in pa:
    p = parse_part(n)
    if p: parts.setdefault(p[0], []).append((p[1], p[2], n))
sh = lambda c: subprocess.run(c, shell=True)
# the job checks out the commit that started the run; move to the newest main so george.json is current
sh('git fetch -q origin main && git checkout -q -B main origin/main')
gj_path = 'george.json'; gj = json.load(open(gj_path)) if os.path.exists(gj_path) else {}
cat = catalog(); changed = False
for bid, lst in parts.items():
    if bid in done: continue
    book = load_book(bid); its = items(book, cat[bid]); have = set()
    for a, z, _ in lst: have.update(range(a, z + 1))
    if have != set(range(len(its))): print(bid, len(have), '/', len(its), 'items'); continue
    W = os.path.abspath('asm_' + bid); shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
    for a, z, n in lst:
        subprocess.run(['gh', 'release', 'download', PARTS_TAG, '--repo', REPO, '-p', n, '-D', W, '--clobber'], check=True)
        with tarfile.open(f'{W}/{n}') as tf: tf.extractall(W)
        os.remove(f'{W}/{n}')
    name, title = nice_name(cat[bid]); pos = 0.0; chs = []
    for idx, (ci, part, _) in enumerate(its):
        d = dur(f'{W}/{idx:05d}.m4a')
        if part == 0: chs.append([ci, pos])
        pos += d
    with open(f'{W}/meta.txt', 'w') as f:
        f.write(f";FFMETADATA1\ntitle={e(title)}\nartist={e(cat[bid]['a'])}\nalbum={e(title)}\ncomment=Read by George\ngenre=Audiobook\n")
        for k, (ci, st) in enumerate(chs):
            en = chs[k + 1][1] if k + 1 < len(chs) else pos
            f.write(f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={int(st*1000)}\nEND={int(en*1000)}\ntitle={e(book['c'][ci]['h'].strip()[:80] or 'Part %d' % (k+1))}\n")
    open(f'{W}/list.txt', 'w').write(''.join(f"file '{W}/{i:05d}.m4a'\n" for i in range(len(its))))
    out = f'{bid}.m4b'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{W}/list.txt', '-i', f'{W}/meta.txt', '-map', '0:a', '-map_metadata', '1', '-map_chapters', '1', '-c', 'copy', '-movflags', '+faststart', '-f', 'mp4', out], check=True)
    subprocess.run(['gh', 'release', 'upload', AUDIO_TAG, out, '--repo', REPO, '--clobber'], check=True)
    for _, _, n in lst: subprocess.run(['gh', 'release', 'delete-asset', PARTS_TAG, n, '--repo', REPO, '-y'])
    gj[bid] = {'dur': round(pos, 1), 'name': name, 'segs': [{'u': f'https://github.com/{REPO}/releases/download/{AUDIO_TAG}/{out}', 'd': round(pos, 2)}],
               'ch': [{'i': ci, 's': 0, 't': round(st, 2)} for ci, st in chs]}
    changed = True; shutil.rmtree(W, ignore_errors=True); os.remove(out)
    print('BOOKDONE', bid, round(pos / 3600, 2), 'h', flush=True)
# heal: any finished book missing from the index gets its entry rebuilt from the published .m4b
for bid in sorted(done):
    if bid in gj or bid not in cat: continue
    try:
        its = items(load_book(bid), cat[bid]); cis = [ci for ci, part, _ in its if part == 0]
        out = f'{bid}.m4b'
        subprocess.run(['gh', 'release', 'download', AUDIO_TAG, '--repo', REPO, '-p', out, '--clobber'], check=True)
        pr = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_chapters', '-show_format', '-of', 'json', out], capture_output=True, text=True).stdout)
        pos = float(pr['format']['duration']); starts = [float(c['start_time']) for c in pr.get('chapters', [])]
        if len(starts) != len(cis): print('heal skip', bid, len(starts), len(cis)); os.remove(out); continue
        gj[bid] = {'dur': round(pos, 1), 'name': nice_name(cat[bid])[0], 'segs': [{'u': f'https://github.com/{REPO}/releases/download/{AUDIO_TAG}/{out}', 'd': round(pos, 2)}],
                   'ch': [{'i': ci, 's': 0, 't': round(st, 2)} for ci, st in zip(cis, starts)]}
        changed = True; os.remove(out); print('HEALED', bid, flush=True)
    except Exception as ex: print('heal fail', bid, ex)
if changed:
    mine = dict(gj)
    sh('git config user.name "Press Reader bot" && git config user.email "actions@users.noreply.github.com"')
    for attempt in range(5):
        sh('git fetch -q origin main && git reset -q --hard origin/main')
        cur = json.load(open(gj_path)) if os.path.exists(gj_path) else {}
        cur.update(mine); json.dump(cur, open(gj_path, 'w'), separators=(',', ':'))
        sh('git add george.json && git commit -q -m "George audiobooks: update index"')
        if sh('git push -q origin HEAD:main').returncode == 0: print('index pushed', len(cur)); break
    else: sys.exit('could not push george.json')
