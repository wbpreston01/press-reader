"""Render items a..b of one book in George's voice; stop safely before the job time limit and upload what finished."""
import sys, os, re, time, wave, subprocess, tarfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
T0 = time.time(); BUDGET = float(os.environ.get('BUDGET', 5 * 3600 + 900))
bid, a, b = sys.argv[1].split(':'); a, b = int(a), int(b)
cat = catalog(); its = items(load_book(bid), cat[bid])
from kokoro_onnx import Kokoro
K = Kokoro('kokoro-v1.0.onnx', 'voices-v1.0.bin'); SR = 24000
W = os.path.abspath('work'); os.makedirs(W, exist_ok=True)
last = a - 1; gap = np.zeros(int(SR * 0.45), dtype='<i2').tobytes(); audio = 0.0
for idx in range(a, b + 1):
    ci, part, texts = its[idx]; wp = f'{W}/{idx:05d}.wav'
    w = wave.open(wp, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); over = False
    for t in texts:
        if time.time() - T0 > BUDGET: over = True; break
        if not re.search(r'\w', t): continue
        try: x, _ = K.create(t, voice='bm_george', speed=1.0, lang='en-gb')
        except Exception as e: print('skip para', idx, str(e)[:80], flush=True); continue
        w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes()); w.writeframes(gap); audio += len(x) / SR
    w.close()
    if over: os.remove(wp); print('budget reached before item', idx, flush=True); break
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', wp, '-c:a', 'aac', '-b:a', '48k', '-ac', '1', '-ar', '24000', f'{W}/{idx:05d}.m4a'], check=True)
    os.remove(wp); last = idx
    el = time.time() - T0; print(f'{bid} item {idx} done ({idx - a + 1}/{b - a + 1}); {audio/60:.0f} min audio in {el/60:.0f} min = {audio/el:.2f}x', flush=True)
if last >= a:
    name = f'{bid}__{a}-{last}.tar'
    with tarfile.open(name, 'w') as tf:
        for idx in range(a, last + 1): tf.add(f'{W}/{idx:05d}.m4a', arcname=f'{idx:05d}.m4a')
    subprocess.run(['gh', 'release', 'upload', PARTS_TAG, name, '--repo', REPO, '--clobber'], check=True)
    print('uploaded', name)
