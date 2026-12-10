/**
 * render3.js: 在 render2 基础上加「CDN 镜像」。
 *
 * 关键改动：
 *   之前所有非 localhost 请求都 failRequest。
 *   但引擎会请求 https://test-wbgame.jlfafafa1.com/aeond/3.8/web-mobile/assets/versions.json
 *   而库里恰好有 /aeon/3.8/web-mobile/assets/versions.json（注意 aeon vs aeond）。
 *   做法：把外网 URL 的 pathname 归一化（去掉尾部 d、去掉 query），
 *        在本地索引里找同路径文件；找到就 200 返回，找不到才拦截。
 *
 * 这样既满足「外网请求 0」，又让引擎拿到必需的数据。
 *
 * Usage: node render3.js <workdir> <port> <cdpPort> <label> [waitSec]
 */
const fs = require('fs');
const http = require('http');
const path = require('path');
const url = require('url');
const zlib = require('zlib');
const { spawn } = require('child_process');
const WebSocket = require('ws');

const GID = 495;
const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const WORK = process.argv[2];
const PORT = parseInt(process.argv[3] || '19150', 10);
const CDP_PORT = parseInt(process.argv[4] || '19650', 10);
const LABEL = process.argv[5] || 'run';
const WAIT_S = parseInt(process.argv[6] || '90', 10);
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

const idx = new Map();          // relPath -> object file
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

/**
 * 把外网 pathname 归一化，尝试在本地索引里匹配。
 * 处理：query、尾部 d（aeond -> aeon）、大小写、路径段数放宽。
 */
function mirrorLookup(pathname) {
  const clean = pathname.replace(/^\/+/, '').split('?')[0];
  const cands = [clean];

  // 去掉重复的 d：aeond/ -> aeon/
  const noD = clean.replace(/\/aeond\//, '/aeon/').replace(/^aeond\//, 'aeon/');
  if (noD !== clean) cands.push(noD);

  // 若首段是域名式前缀，尝试去掉
  const parts = clean.split('/');
  if (parts.length > 2) cands.push(parts.slice(1).join('/'));

  // 先精确匹配
  for (const c of cands) {
    if (idx.has(c)) return { rel: c, obj: idx.get(c) };
  }

  // 再按结尾 2 段做后缀匹配（索引里查 obj）
  const tail2 = parts.slice(-2).join('/');
  for (const rel of relSet) {
    if (!rel.endsWith(tail2)) continue;
    const obj = idx.get(rel);
    if (obj) return { rel, obj };
  }
  return null;
}

const MIME = { '.js':'application/javascript','.json':'application/json','.html':'text/html',
  '.css':'text/css','.png':'image/png','.jpg':'image/jpeg','.webp':'image/webp',
  '.mp3':'audio/mpeg','.ttf':'font/ttf','.woff':'font/woff','.wasm':'application/wasm',
  '.bin':'application/octet-stream','.cconb':'application/cconb+json','.plist':'text/xml',
  '.zip':'application/zip','.astc':'application/octet-stream','.txt':'text/plain','.mp4':'video/mp4' };

const servedLog = [];
const mirroredLog = [];
const blockedLog = [];

function sendFile(res, f) {
  const data = fs.readFileSync(f);
  res.writeHead(200, {
    'Content-Type': MIME[path.extname(f).toLowerCase()] || 'application/octet-stream',
    'Access-Control-Allow-Origin': '*',
    'Content-Length': data.length,
  });
  res.end(data);
}

function makeServer() {
  return http.createServer((req, res) => {
    const u = url.parse(req.url, true);
    let p = decodeURIComponent(u.pathname).replace(/^\/+/, '');

    if (/sso-login\.api$/.test(p)) {
      let b=''; req.on('data',c=>b+=c); req.on('end',()=>{
        const j = JSON.stringify({code:0,error:0,msg:'ok',data:{token:'mock',ssoKey:'mock',
          accountId:495001,accountName:'Mock495',balance:1000000,currency:'USD',
          gameId:495,lang:'en-US',apiId:2,loginFrom:'trial',demo:true}});
        res.writeHead(200,{'Content-Type':'application/json','Access-Control-Allow-Origin':'*',
          'Content-Length':Buffer.byteLength(j)}); res.end(j); });
      return;
    }
    if (/\/fg\/req$/.test(p)) {
      let b=''; req.on('data',c=>b+=c); req.on('end',()=>{
        const j = JSON.stringify({code:0,error:0,msg:'ok',cmd:'x',
          data:{balance:1000000,win:0,bet:0,result:[],totalWin:0,gameMode:0}});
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

    // 镜像端点：/__cdn/<encoded path>
    if (u.pathname.startsWith('/__cdn/')) {
      const raw = decodeURIComponent(u.pathname.slice(7));
      const hit = mirrorLookup(raw);
      if (hit) {
        mirroredLog.push({ url: raw, rel: hit.rel });
        return sendFile(res, hit.obj);
      }
      blockedLog.push('cdn-miss:' + raw);
      res.writeHead(404); res.end('cdn miss'); return;
    }

    const hit = idx.get(p);
    if (hit) {
      let f = hit;
      if (useTreated && manFiles.has(p)) {
        const t = path.join(WORK, 'files', p);
        if (fs.existsSync(t)) f = t;
      }
      servedLog.push(p);
      return sendFile(res, f);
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

const PROBE = `(function(){
  var s = '';
  function add(k, fn) { try { s += k + '=' + fn() + ';'; } catch (e) { s += k + '!;'; } }
  add('rs', function(){ return document.readyState; });
  add('cc', function(){ return typeof cc; });
  add('raf', function(){ return window.__raf || 0; });
  add('scene', function(){
    if (typeof cc === 'undefined' || !cc.director || typeof cc.director.getScene !== 'function') return 'na';
    var sc = cc.director.getScene();
    return sc ? ('' + sc.name) : 'null';
  });
  add('nodes', function(){
    if (typeof cc === 'undefined' || !cc.director || typeof cc.director.getScene !== 'function') return -1;
    var sc = cc.director.getScene();
    if (!sc) return 0;
    var n = 0, q = [sc];
    while (q.length) { var x = q.pop(); if (!x) continue; n++; if (x.children) q.push.apply(q, x.children); }
    return n;
  });
  add('gl', function(){
    var c = document.querySelector('canvas');
    if (!c) return 'nocanvas';
    var g = c.getContext('webgl2') || c.getContext('webgl');
    return g ? 'ok' : 'null';
  });
  return s;
})()`;

async function main() {
  buildIndex();
  const GL_MODE = process.env.GL_MODE || 'swiftshader';
  const GL_FLAGS = GL_MODE === 'none' ? []
    : GL_MODE === 'disablegpu' ? ['--disable-gpu']
    : ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
  log(`[${LABEL}] mode=${useTreated ? 'TREATED' : 'ORIGINAL'} GL=${GL_MODE} idx=${idx.size}`);

  const server = makeServer();
  await new Promise(r => server.listen(PORT, '127.0.0.1', r));

  const ud = path.join(require('os').tmpdir(), 'bxs_r3_'+Date.now());
  fs.mkdirSync(ud, { recursive: true });
  const ep = spawn(EDGE, ['--headless=new', `--remote-debugging-port=${CDP_PORT}`,
    `--user-data-dir=${ud}`, '--no-first-run', '--no-default-browser-check',
    '--no-sandbox', '--disable-extensions',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding',
    '--window-size=1280,720', '--autoplay-policy=no-user-gesture-required',
    ...GL_FLAGS, 'about:blank'], { stdio: 'ignore' });

  let ver = null;
  for (let i = 0; i < 40; i++) {
    await sleep(500);
    try { ver = await getJson(`http://127.0.0.1:${CDP_PORT}/json/version`); if (ver) break; } catch (e) {}
  }
  if (!ver) { log('EDGE_FAIL'); process.exit(3); }

  const tab = await putJson(`http://127.0.0.1:${CDP_PORT}/json/new?about:blank`);
  const cdp = new CDP(tab.webSocketDebuggerUrl);
  await cdp.connect();
  for (const d of ['Runtime','Page','Log']) await cdp.call(`${d}.enable`, {}, 8000);

  await cdp.call('Page.addScriptToEvaluateOnNewDocument', { source: `
    window.__raf = 0;
    (function(){ try { var o = window.requestAnimationFrame;
      window.requestAnimationFrame = function(cb){ window.__raf++; return o.call(window, cb); }; } catch(e){} })();
  `});

  // 路由：本地放行；外网若能在索引里镜像则改写到 /__cdn/；否则拦截
  await cdp.call('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  const localPrefix = [`http://localhost:${PORT}/`, `http://127.0.0.1:${PORT}/`];
  const NO_BLOCK = process.env.NO_BLOCK === '1';

  setInterval(async () => {
    for (;;) {
      const i = cdp.events.findIndex(e => e.method === 'Fetch.requestPaused');
      if (i < 0) break;
      const ev = cdp.events.splice(i, 1)[0];
      const { requestId, request } = ev.params;
      const u = request.url;

      if (localPrefix.some(x => u.startsWith(x))
          || u.startsWith('data:') || u.startsWith('blob:')
          || u.startsWith('virtual:') || u.startsWith('chrome-extension:')) {
        await cdp.call('Fetch.continueRequest', { requestId }, 8000);
        continue;
      }

      if (NO_BLOCK) { await cdp.call('Fetch.continueRequest', { requestId }, 8000); continue; }

      // 尝试镜像
      let pn = '';
      try { pn = new URL(u).pathname; } catch (e) { pn = u; }
      const hit = mirrorLookup(pn);
      if (hit) {
        const newUrl = `http://localhost:${PORT}/__cdn/${encodeURIComponent(pn)}`;
        mirroredLog.push({ from: u.slice(0, 110), rel: hit.rel });
        await cdp.call('Fetch.continueRequest', { requestId, url: newUrl }, 8000);
      } else {
        blockedLog.push(u.slice(0, 140));
        await cdp.call('Fetch.failRequest', { requestId, errorReason: 'Aborted' }, 8000);
      }
    }
  }, 15);

  await cdp.call('Page.navigate', {
    url: `http://localhost:${PORT}/bkex/?ssoKey=mock495&lang=en-US&gameId=495&loginFrom=trial`
  });

  const outDir = path.join(__dirname, 'shots');
  fs.mkdirSync(outDir, { recursive: true });

  const t0 = Date.now();
  let lastProbe = '', best = null, bestShot = null;
  const rounds = Math.ceil(WAIT_S / 6);
  for (let k = 0; k < rounds; k++) {
    await sleep(6000);
    const r = await cdp.call('Runtime.evaluate', { expression: PROBE, returnByValue: true }, 6000);
    if (!r.error) lastProbe = String((r.result.result || {}).value || '');

    const shot = await cdp.call('Page.captureScreenshot', { format: 'png' }, 15000);
    let stat = null;
    if (shot.result && shot.result.data) {
      const buf = Buffer.from(shot.result.data, 'base64');
      try {
        const img = decodePNG(buf);
        stat = analyzePixels(img);
        const score = stat.distinctColors * 1000 + Math.round(stat.nonBgRatio * 100000);
        if (!best || score > best.score) {
          best = { score, ...stat, at: ((Date.now()-t0)/1000).toFixed(0) };
          bestShot = path.join(outDir, `r3-${LABEL}.png`);
          fs.writeFileSync(bestShot, buf);
        }
      } catch (e) { stat = { err: String(e).slice(0, 50), distinctColors: 0, nonBgRatio: 0 }; }
    }
    log(`  t=${((Date.now()-t0)/1000).toFixed(0)}s ${lastProbe}` +
        (stat ? ` | colors=${stat.distinctColors} nonBg=${stat.nonBgRatio}` : ''));
    if (best && best.distinctColors > 200 && best.nonBgRatio > 0.1) break;
  }

  const exceptions = [];
  for (const e of cdp.events) {
    if (e.method === 'Runtime.exceptionThrown') {
      const d = e.params.exceptionDetails || {};
      exceptions.push((((d.exception||{}).description) || d.text || '').split('\n').slice(0,2).join(' | ').slice(0, 200));
    }
  }

  log('');
  log(`RESULT ${LABEL}`);
  log(`  final: ${lastProbe}`);
  if (best) log(`  best  : colors=${best.distinctColors} nonBg=${best.nonBgRatio} @${best.at}s`);
  log(`  exceptions=${exceptions.length}`);
  exceptions.slice(0, 6).forEach(e => log('    ' + e));
  log(`  served=${servedLog.length} mirrored=${mirroredLog.length} blocked=${blockedLog.length}`);
  mirroredLog.slice(0, 8).forEach(m => log(`    MIRROR ${m.rel}  <-  ${m.from}`));
  blockedLog.slice(0, 8).forEach(u => log(`    BLOCK  ${u}`));
  if (bestShot) log(`  shot=${bestShot}`);

  const sceneM = lastProbe.match(/scene=([^;]+)/);
  const nodesM = lastProbe.match(/nodes=(-?\d+)/);
  const scene = sceneM ? sceneM[1] : null;
  const nodes = nodesM ? parseInt(nodesM[1], 10) : 0;
  const rendered = best && best.distinctColors > 200 && best.nonBgRatio > 0.1;
  log(`  scene=${scene} nodes=${nodes}`);
  log(`  VERDICT=${rendered ? 'RENDERED' : (nodes > 0 ? 'SCENE_NO_PIXELS' : 'NOT_RENDERED')}`);

  cdp.close();
  try { ep.kill(); } catch (e) {}
  server.close();
  process.exit(0);
}

// ---- PNG 解码（同 render2）
function decodePNG(buf) {
  if (buf.slice(0, 8).toString('hex') !== '89504e470d0a1a0a') throw new Error('not png');
  let off = 8, w = 0, h = 0, bitDepth = 8, colorType = 6, interlace = 0;
  const idat = [];
  while (off < buf.length) {
    const len = buf.readUInt32BE(off);
    const type = buf.slice(off + 4, off + 8).toString('ascii');
    const data = buf.slice(off + 8, off + 8 + len);
    if (type === 'IHDR') {
      w = data.readUInt32BE(0); h = data.readUInt32BE(4);
      bitDepth = data[8]; colorType = data[9]; interlace = data[12];
    } else if (type === 'IDAT') idat.push(data);
    else if (type === 'IEND') break;
    off += 12 + len;
  }
  if (bitDepth !== 8 || interlace !== 0) throw new Error('png fmt');
  const ch = colorType === 6 ? 4 : colorType === 2 ? 3 : colorType === 0 ? 1 : 0;
  if (!ch) throw new Error('ct' + colorType);
  const raw = zlib.inflateSync(Buffer.concat(idat));
  const stride = w * ch;
  const out = Buffer.alloc(w * h * 4);
  const prev = Buffer.alloc(stride), cur = Buffer.alloc(stride);
  let p = 0;
  for (let y = 0; y < h; y++) {
    const filter = raw[p++];
    raw.copy(cur, 0, p, p + stride); p += stride;
    for (let x = 0; x < stride; x++) {
      const a = x >= ch ? cur[x - ch] : 0, b = prev[x], c = x >= ch ? prev[x - ch] : 0;
      let v = cur[x];
      if (filter === 1) v = (v + a) & 0xff;
      else if (filter === 2) v = (v + b) & 0xff;
      else if (filter === 3) v = (v + ((a + b) >> 1)) & 0xff;
      else if (filter === 4) {
        const pa = Math.abs(b - c), pb = Math.abs(a - c), pc = Math.abs(a + b - 2 * c);
        v = (v + ((pa <= pb && pa <= pc) ? a : (pb <= pc ? b : c))) & 0xff;
      }
      cur[x] = v;
    }
    for (let x = 0; x < w; x++) {
      const si = x * ch, di = (y * w + x) * 4;
      if (ch >= 3) {
        out[di] = cur[si]; out[di+1] = cur[si+1]; out[di+2] = cur[si+2];
        out[di+3] = ch === 4 ? cur[si+3] : 255;
      } else { out[di] = out[di+1] = out[di+2] = cur[si]; out[di+3] = 255; }
    }
    cur.copy(prev);
  }
  return { w, h, pixels: out };
}

function analyzePixels(img) {
  const { w, h, pixels } = img;
  const colors = new Set();
  let nonBg = 0, total = 0;
  for (let y = 0; y < h; y += 4) {
    for (let x = 0; x < w; x += 4) {
      const i = (y * w + x) * 4;
      const r = pixels[i], g = pixels[i+1], b = pixels[i+2];
      total++;
      if (colors.size < 5000) colors.add((r >> 3) + ',' + (g >> 3) + ',' + (b >> 3));
      if (Math.abs(r - pixels[0]) + Math.abs(g - pixels[1]) + Math.abs(b - pixels[2]) > 24) nonBg++;
    }
  }
  return { distinctColors: colors.size, nonBgRatio: total ? +(nonBg / total).toFixed(3) : 0 };
}

main().catch(e => { console.error(e); process.exit(2); });
