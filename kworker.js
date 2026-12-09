// Press Reader natural voice: runs the Kokoro voice model on this phone, no Claude and no server needed.
import { KokoroTTS } from 'https://cdn.jsdelivr.net/npm/kokoro-js@1.2.1/dist/kokoro.web.js';
const ID = 'onnx-community/Kokoro-82M-v1.0-ONNX';
let tts = null, loading = null, dev = 'wasm', q = [], busy = false;
const prog = p => { if (p && p.status === 'progress' && /onnx/.test(p.file || '') && p.total) postMessage({type: 'progress', loaded: p.loaded, total: p.total}); };
async function load(){
  if (tts) return tts;
  if (!loading) loading = (async () => {
    let gpu = false;
    try { if (self.navigator && navigator.gpu) gpu = !!(await navigator.gpu.requestAdapter()); } catch(e){}
    if (gpu){
      try { tts = await KokoroTTS.from_pretrained(ID, {dtype: 'fp32', device: 'webgpu', progress_callback: prog}); dev = 'webgpu'; }
      catch(e){ tts = null; }
    }
    if (!tts){ tts = await KokoroTTS.from_pretrained(ID, {dtype: 'q8', device: 'wasm', progress_callback: prog}); dev = 'wasm'; }
    postMessage({type: 'ready', dev});
    return tts;
  })().catch(e => { loading = null; throw e; });
  return loading;
}
async function pump(){
  if (busy) return; busy = true;
  while (q.length){
    const {id, text, voice} = q.shift();
    try {
      const t = await load(), t0 = performance.now();
      const a = await t.generate(text, {voice});
      const blob = a.toBlob();
      postMessage({type: 'audio', id, blob, secs: a.audio.length / a.sampling_rate, ms: performance.now() - t0});
    } catch(err){ postMessage({type: 'error', id, msg: String(err && err.message || err)}); }
  }
  busy = false;
}
onmessage = e => {
  const m = e.data;
  if (m.type === 'cancel'){ const keep = new Set(m.keep || []); q.filter(x => !keep.has(x.id)).forEach(x => postMessage({type: 'error', id: x.id, msg: 'cancelled'})); q = q.filter(x => keep.has(x.id)); return; }
  if (m.type === 'warm'){ load().catch(err => postMessage({type: 'fail', msg: String(err && err.message || err)})); return; }
  q.push(m); pump();
};
