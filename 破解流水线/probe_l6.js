/**
 * probe_l6.js: 按 claude 给的判别法，区分 L6() 空对象的三种成因。
 *
 * claude 的原话：
 *   - Same object fills in later -> lazy（读太早，推迟 [40] 调用）
 *   - Stays empty, and a fresh L6hQW.L6() is also empty -> not lazy
 *   - Writer never runs -> silent upstream failure
 *   - Writer runs then cleared -> anti-tamper blanking
 *
 * 探针只用字符串拼接，避开被替换的数组方法。
 * 用法: node probe_l6.js <workdir> <port> <cdpPort>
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
const PORT = parseInt(process.argv[3] || '19270', 10);
const CDP_PORT = parseInt(process.argv[4] || '19770', 10);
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
const idx = new Map();
const relSet = new Set();
function buildIndex() {
  for (const site of ['full', 'full-heibao', 'client-en']) {
    const mp = path.join(BASE, 'games', String(GID), site, 'manifest.jsonl');
    if (!fs.existsSync(mp)) continue;
    for (const line of fs.readFileSync(mp, 'utf8').split('\n')) {
      if (!line.trim()) continue;
      let d; try { d = JSON.parse(line); } catch (e) { continue; }
      const m = (d.u || '').match(/^https?:\/\/[^/]+\/(.+)$/);
      if (!m || !d.sha256) continue;
      const rel = m[1].split('?')[0];
      relSet.add(rel);
      if (idx.has(rel)) continue;
      const obj = path.join(BASE, 'objects', d.sha256.slice(0, 2), d.sha256);
      if (fs.existsSync(obj)) idx.set(rel, obj);
    }
  }
}
function mirrorLookup(pathname) {
  const clean = pathname.replace(/^\/+/, '').split('?')[0];
  const cands = [clean];
  const noD = clean.replace(/\/aeond\//, '/aeon/').replace(/^aeond\//, 'aeon/');
  if (noD !== clean) cands.push(noD);
  const parts = clean.split('/');
  if (parts.length > 2) cands.push(parts.slice(1).join('/'));
  for (const c of cands) if (idx.has(c)) return { rel: c, obj: idx.get(c) };
  const tail2 = parts.slice(-2).join('/');
  for (const rel of relSet) {
    if (!rel.endsWith(tail2)) continue;
    const obj = idx.get(rel);
    if (obj) return { rel, obj };
  }
  return null;
}
const MIME = { '.js':'application/javascript','.json':'application/json','.html':'text/html',
  '.css':'text/css','.png':'image/png','.webp':'image/webp','.wasm':'application/wasm' };
function makeServer() {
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
    if (u.pathname.startsWith('/__cdn/')) {
      const raw = decodeURIComponent(u.pathname.slice(7));
      const hit = mirrorLookup(raw);
      if (hit) {
        const data = fs.readFileSync(hit.obj);
        res.writeHead(200,{'Content-Type':MIME[path.extname(hit.obj).toLowerCase()]||'application/octet-stream',
          'Access-Control-Allow-Origin':'*','Content-Length':data.length});
        res.end(data); return;
      }
      res.writeHead(404); res.end('x'); return;
    }
    const hit = idx.get(p);
    if (hit) {
      let f = hit;
      if (useTreated && manFiles.has(p)) {
        const t = path.join(WORK, 'files', p);
        if (fs.existsSync(t)) f = t;
      }
      const data = fs.readFileSync(f);
      res.writeHead(200,{'Content-Type':MIME[path.extname(f).toLowerCase()]||'application/octet-stream',
        'Access-Control-Allow-Origin':'*','Content-Length':data.length});
      res.end(data); return;
    }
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
      }, timeoutMs || 15000);
      this.pending.set(id, (m) => { clearTimeout(timer); resolve(m); });
      try { this.ws.send(JSON.stringify({ id, method, params: params || {} })); }
      catch (e) { clearTimeout(timer); resolve({ error: String(e) }); }
    });
  }
  close() { try { this.ws.close(); } catch (e) {} }
}
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

// claude 的判别探针：持有引用，跨越 500ms 再读；同时新建一个引用对比
const PROBE = `(function(){
  var s = '';
  function N(o) { try { var c = 0; for (var k in o) c++; return c; } catch (e) { return 'E'; } }
  try {
    if (typeof L6hQW === 'undefined') return 'no-L6hQW';
    if (!L6hQW.L6) return 'no-L6';
    var o1 = L6hQW.L6();
    s += 't0=' + N(o1) + ';';
    if (window.__o1 === undefined) window.__o1 = o1;
    var o2 = L6hQW.L6();
    s += 'fresh=' + N(o2) + ';';
    s += 'same=' + (o1 === o2) + ';';
    s += 'proto=' + (o1 && o1.constructor ? ('' + o1.constructor.name) : '?') + ';';
    s += 't40=' + (typeof o1[40]) + ';';
    s += 't9=' + (typeof o1[9]) + ';';
    s += 'own=' + (o1 && o1.constructor === Object ? 'plain' : 'custom') + ';';
    return s;
  } catch (e) { return 'THROW ' + ('' + e).slice(0, 90); }
})()`;

const PROBE_LATER = `(function(){
  var s = '';
  function N(o) { try { var c = 0; for (var k in o) c++; return c; } catch (e) { return 'E'; } }
  try {
    if (window.__o1 === undefined) return 'no-held';
    s += 'held=' + N(window.__o1) + ';';
    s += 'held40=' + (typeof window.__o1[40]) + ';';
    var o3 = L6hQW.L6();
    s += 'fresh2=' + N(o3) + ';';
    return s;
  } catch (e) { return 'THROW ' + ('' + e).slice(0, 90); }
})()`;

async function main() {
  buildIndex();
  log(`mode=${useTreated ? 'TREATED' : 'ORIGINAL'}  ${WORK}`);
  const server = makeServer();
  await new Promise(r => server.listen(PORT, '127.0.0.1', r));

  const ud = path.join(require('os').tmpdir(), 'bxs_pl6_'+Date.now());
  fs.mkdirSync(ud, { recursive: true });
  const ep = spawn(EDGE, ['--headless=new', `--remote-debugging-port=${CDP_PORT}`,
    `--user-data-dir=${ud}`, '--no-first-run', '--no-default-browser-check',
    '--no-sandbox', '--disable-extensions', '--use-gl=angle', '--use-angle=swiftshader',
    '--enable-unsafe-swiftshader', '--window-size=1280,720', 'about:blank'],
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

  await cdp.call('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  const localPrefix = [`http://localhost:${PORT}/`, `http://127.0.0.1:${PORT}/`];
  setInterval(async () => {
    for (;;) {
      const i = cdp.events.findIndex(e => e.method === 'Fetch.requestPaused');
      if (i < 0) break;
      const ev = cdp.events.splice(i, 1)[0];
      const { requestId, request } = ev.params;
      const u = request.url;
      if (localPrefix.some(x => u.startsWith(x)) || u.startsWith('data:') || u.startsWith('blob:')
          || u.startsWith('virtual:') || u.startsWith('chrome-extension:')) {
        await cdp.call('Fetch.continueRequest', { requestId }, 8000);
        continue;
      }
      let pn = '';
      try { pn = new URL(u).pathname; } catch (e) { pn = u; }
      const hit = mirrorLookup(pn);
      if (hit) {
        await cdp.call('Fetch.continueRequest', { requestId,
          url: `http://localhost:${PORT}/__cdn/${encodeURIComponent(pn)}` }, 8000);
      } else {
        await cdp.call('Fetch.failRequest', { requestId, errorReason: 'Aborted' }, 8000);
      }
    }
  }, 15);

  await cdp.call('Page.navigate', {
    url: `http://localhost:${PORT}/bkex/?ssoKey=mock495&lang=en-US&gameId=495&loginFrom=trial`
  });

  // t0: 尽早读
  await sleep(3000);
  const r1 = await cdp.call('Runtime.evaluate', { expression: PROBE, returnByValue: true }, 8000);
  log(`  t0(3s)  : ${r1.error ? 'TIMEOUT' : String((r1.result.result||{}).value||'')}`);

  // t1: 500ms 后再读同一个引用
  await sleep(500);
  const r2 = await cdp.call('Runtime.evaluate', { expression: PROBE_LATER, returnByValue: true }, 8000);
  log(`  t1(+0.5s): ${r2.error ? 'TIMEOUT' : String((r2.result.result||{}).value||'')}`);

  // t2: 再等 5s
  await sleep(5000);
  const r3 = await cdp.call('Runtime.evaluate', { expression: PROBE_LATER, returnByValue: true }, 8000);
  log(`  t2(+5s) : ${r3.error ? 'TIMEOUT' : String((r3.result.result||{}).value||'')}`);

  log('\n=== 判别（按 claude 的方法）');
  log('  t0 有属性 / t1 同引用变多  -> lazy（读太早）');
  log('  t0 空 + fresh 也空 + t1 仍空 -> 非惰性，需要查 writer');

  cdp.close();
  try { ep.kill(); } catch (e) {}
  server.close();
  process.exit(0);
}
main().catch(e => { console.error(e); process.exit(2); });
