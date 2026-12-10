/**
 * proof.js: 用 claude 指出的"精确状态重复"判据，证明 U3 是否为死循环。
 *
 * 判据：同一位置 + 全部局部变量完全一致 + 代码确定性 → 必然死循环。
 * 做法：暂停两次，读 U3 帧的 (s1k, G1, S8, z_)，比较是否完全相同。
 *      若 G1 不同（递增），说明在推进，不是死循环。
 *      同时按 G1 的增量推算 ETA。
 */
const fs = require('fs');
const http = require('http');
const path = require('path');
const url = require('url');
const { spawn } = require('child_process');
const WebSocket = require('ws');

const GID = 495;
const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const WORK = process.argv[2];
const PORT = parseInt(process.argv[3] || '18970', 10);
const CDP_PORT = parseInt(process.argv[4] || '19470', 10);
const EDGE = ['C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
              'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe']
             .find(p => fs.existsSync(p));
const log = (...a) => console.log(...a);

const useTreated = WORK !== 'ORIGINAL' && fs.existsSync(path.join(WORK, 'files'));
const manFiles = new Map();
if (useTreated && fs.existsSync(path.join(WORK, 'manifest.json'))) {
  const man = JSON.parse(fs.readFileSync(path.join(WORK, 'manifest.json'), 'utf8'));
  for (const f of (man.files || [])) manFiles.set(f.path, f);
}

function buildIndex() {
  const idx = new Map();
  for (const site of ['full', 'full-heibao', 'client-en']) {
    const mp = path.join(BASE, 'games', String(GID), site, 'manifest.jsonl');
    if (!fs.existsSync(mp)) continue;
    for (const line of fs.readFileSync(mp, 'utf8').split('\n')) {
      if (!line.trim()) continue;
      let d; try { d = JSON.parse(line); } catch (e) { continue; }
      const m = (d.u || '').match(/^https?:\/\/[^/]+\/(.+)$/);
      if (!m || !d.sha256) continue;
      const rel = m[1].split('?')[0];
      if (idx.has(rel)) continue;
      const obj = path.join(BASE, 'objects', d.sha256.slice(0, 2), d.sha256);
      if (fs.existsSync(obj)) idx.set(rel, { obj });
    }
  }
  return idx;
}

const MIME = { '.js':'application/javascript','.json':'application/json','.html':'text/html',
  '.css':'text/css','.png':'image/png','.jpg':'image/jpeg','.webp':'image/webp',
  '.mp3':'audio/mpeg','.ttf':'font/ttf','.woff':'font/woff','.wasm':'application/wasm',
  '.bin':'application/octet-stream','.cconb':'application/cconb+json','.plist':'text/xml',
  '.zip':'application/zip','.astc':'application/octet-stream','.txt':'text/plain','.mp4':'video/mp4' };

function makeServer(idx) {
  return http.createServer((req, res) => {
    const u = url.parse(req.url, true);
    let p = decodeURIComponent(u.pathname).replace(/^\/+/, '');
    if (/sso-login\.api$/.test(p)) {
      let b=''; req.on('data',c=>b+=c); req.on('end',()=>{
        const j = JSON.stringify({code:0,data:{token:'m',ssoKey:'m',balance:1000000,gameId:495}});
        res.writeHead(200,{'Content-Type':'application/json','Access-Control-Allow-Origin':'*',
          'Content-Length':Buffer.byteLength(j)}); res.end(j); });
      return;
    }
    if (/\/fg\/req$/.test(p)) {
      let b=''; req.on('data',c=>b+=c); req.on('end',()=>{
        const j = JSON.stringify({code:0,data:{balance:1000000,win:0,bet:0,result:[]}});
        res.writeHead(200,{'Content-Type':'application/json','Access-Control-Allow-Origin':'*',
          'Content-Length':Buffer.byteLength(j)}); res.end(j); });
      return;
    }
    if (/^fg\/?$/.test(p)) { res.writeHead(204); res.end(); return; }
    if (/PlusTrial|LoginTrial/.test(p)) {
      res.writeHead(302,{Location:`/bkex/?gameId=${GID}&demo=true`}); res.end(); return; }
    if (p===''||p==='bkex'||p==='bkex/'||p==='index.html'||p==='bkex/index.html') {
      res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});
      res.end(fs.readFileSync(path.join(BASE,'games',String(GID),'page.html'))); return; }
    const hit = idx.get(p);
    if (hit) {
      let f = hit.obj;
      if (useTreated && manFiles.has(p)) {
        const t = path.join(WORK, 'files', p);
        if (fs.existsSync(t)) f = t;
      }
      const data = fs.readFileSync(f);
      res.writeHead(200,{'Content-Type':MIME[path.extname(f).toLowerCase()]||'application/octet-stream',
        'Access-Control-Allow-Origin':'*','Content-Length':data.length});
      res.end(data); return; }
    res.writeHead(404); res.end('nf');
  });
}

const getJson = (u) => new Promise((res,rej)=>http.get(u,r=>{let d='';r.on('data',c=>d+=c);
  r.on('end',()=>{try{res(JSON.parse(d))}catch(e){rej(e)}})}).on('error',rej));
const putJson = (u) => new Promise((res,rej)=>{const q=http.request(u,{method:'PUT'},r=>{
  let d='';r.on('data',c=>d+=c);r.on('end',()=>{try{res(JSON.parse(d))}catch(e){res({})}})});
  q.on('error',rej);q.end();});

class CDP {
  constructor(wsUrl) { this.wsUrl = wsUrl; this.id = 0; this.pending = new Map(); this.events = []; }
  async connect() {
    this.ws = new WebSocket(this.wsUrl, { perMessageDeflate: false, maxPayload: 256*1024*1024 });
    await new Promise((res, rej) => { this.ws.once('open', res); this.ws.once('error', rej); });
    this.ws.on('message', (data) => {
      let m; try { m = JSON.parse(data.toString()); } catch (e) { return; }
      if (m.id && this.pending.has(m.id)) { this.pending.get(m.id)(m); this.pending.delete(m.id); }
      else if (m.method) this.events.push(m);
    });
  }
  call(method, params, timeoutMs) {
    const id = ++this.id;
    return new Promise((resolve) => {
      const timer = setTimeout(() => {
        if (this.pending.has(id)) { this.pending.delete(id); resolve({ error: 'timeout', method }); }
      }, timeoutMs || 20000);
      this.pending.set(id, (m) => { clearTimeout(timer); resolve(m); });
      try { this.ws.send(JSON.stringify({ id, method, params: params || {} })); }
      catch (e) { clearTimeout(timer); resolve({ error: String(e) }); }
    });
  }
  close() { try { this.ws.close(); } catch (e) {} }
}

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

async function sample(cdp, tag) {
  cdp.events = cdp.events.filter(e => e.method !== 'Debugger.paused');
  const t0 = Date.now();
  const p = await cdp.call('Debugger.pause', {}, 30000);
  if (p.error) { log(`  [${tag}] pause timeout`); return null; }
  await sleep(1200);
  const paused = cdp.events.find(e => e.method === 'Debugger.paused');
  if (!paused) { log(`  [${tag}] no paused event`); return null; }

  const frames = paused.params.callFrames || [];
  const top = frames[0] || {};
  const loc = `${(top.functionName||'anon')}@${top.location.lineNumber+1}:${top.location.columnNumber+1}`;

  const vars = {};
  for (const sc of (top.scopeChain || []).slice(0, 2)) {
    if (!sc.object || !sc.object.objectId) continue;
    const pr = await cdp.call('Runtime.getProperties',
      { objectId: sc.object.objectId, ownProperties: true }, 12000);
    if (pr.error) continue;
    for (const x of (pr.result.result || [])) {
      if (!x.value || !('value' in x.value)) continue;
      vars[x.name] = x.value.value;
    }
  }
  await cdp.call('Debugger.resume', {}, 12000);
  return { tag, loc, vars, depth: frames.length };
}

async function main() {
  const idx = buildIndex();
  log(`index=${idx.size} mode=${useTreated ? 'TREATED' : 'ORIGINAL'}`);
  const server = makeServer(idx);
  await new Promise(r => server.listen(PORT, '127.0.0.1', r));

  const ud = path.join(require('os').tmpdir(), 'bxs_pf_'+Date.now());
  fs.mkdirSync(ud, { recursive: true });
  const ep = spawn(EDGE, ['--headless=new', `--remote-debugging-port=${CDP_PORT}`,
    `--user-data-dir=${ud}`, '--no-first-run', '--no-default-browser-check', '--disable-gpu',
    '--no-sandbox', '--disable-extensions', '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding', '--window-size=1280,720', 'about:blank'],
    { stdio: 'ignore' });

  let ver = null;
  for (let i = 0; i < 40; i++) {
    await sleep(500);
    try { ver = await getJson(`http://127.0.0.1:${CDP_PORT}/json/version`); if (ver) break; } catch (e) {}
  }
  if (!ver) { log('EDGE_FAIL'); process.exit(3); }

  const tab = await putJson(`http://127.0.0.1:${CDP_PORT}/json/new?about:blank`);
  const cdp = new CDP(tab.webSocketDebuggerUrl);
  await cdp.connect();
  await cdp.call('Runtime.enable');
  await cdp.call('Page.enable');
  await cdp.call('Debugger.enable');

  await cdp.call('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  const allow = [`http://localhost:${PORT}/`, `http://127.0.0.1:${PORT}/`];
  setInterval(async () => {
    for (;;) {
      const i = cdp.events.findIndex(e => e.method === 'Fetch.requestPaused');
      if (i < 0) break;
      const ev = cdp.events.splice(i, 1)[0];
      const { requestId, request } = ev.params;
      const u = request.url;
      if (allow.some(x => u.startsWith(x)) || u.startsWith('data:') || u.startsWith('blob:')
          || u.startsWith('virtual:') || u.startsWith('chrome-extension:')) {
        await cdp.call('Fetch.continueRequest', { requestId }, 8000);
      } else {
        await cdp.call('Fetch.failRequest', { requestId, errorReason: 'Aborted' }, 8000);
      }
    }
  }, 20);

  await cdp.call('Page.navigate', {
    url: `http://localhost:${PORT}/bkex/?ssoKey=mock495&lang=en-US&gameId=495&loginFrom=trial`
  });

  await sleep(8000);
  const samples = [];
  for (let k = 0; k < 4; k++) {
    const t = Date.now();
    const s = await sample(cdp, `s${k+1}`);
    if (s) { s.at = Date.now(); samples.push(s); }
    log(`  样本${k+1}: ${s ? s.loc : 'FAIL'}  G1=${s ? s.vars.G1 : '-'}  s1k=${s ? s.vars.s1k : '-'}`);
    await sleep(4000);
  }

  log('\n=== 死循环判据（claude 的精确状态重复法）');
  if (samples.length >= 2) {
    const a = samples[0], b = samples[samples.length-1];
    const sameLoc = a.loc === b.loc;
    const keys = Object.keys(a.vars);
    const diff = keys.filter(k => String(a.vars[k]) !== String(b.vars[k]));
    log(`  同位置: ${sameLoc}`);
    log(`  变量差异: ${diff.length ? diff.map(k => `${k}: ${a.vars[k]} -> ${b.vars[k]}`).join(', ') : '无（完全相同）'}`);
    if (diff.length > 0) {
      log(`  >>> 判定: 在推进（非死循环）`);
      const g1a = a.vars.G1, g1b = b.vars.G1;
      const s8 = a.vars.S8;
      if (typeof g1a === 'number' && typeof g1b === 'number' && typeof s8 === 'number') {
        const rate = (g1b - g1a) / ((b.at - a.at) / 1000);
        log(`  G1 增速 ${rate.toFixed(0)}/s, 剩余 ${(s8 - g1b).toLocaleString()}, ETA ${((s8-g1b)/rate/60).toFixed(1)} 分钟`);
      }
    } else if (sameLoc) {
      log(`  >>> 判定: 死循环（同位置 + 全变量相同 + 确定性代码）`);
    }
  }

  cdp.close();
  try { ep.kill(); } catch (e) {}
  server.close();
  process.exit(0);
}
main().catch(e => { console.error(e); process.exit(2); });
