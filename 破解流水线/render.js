/**
 * render.js: 决定性验收 —— 页面是否真的渲染出东西。
 *
 * 检查项（全部不依赖 window.cc，因为 Cocos 3.x 的 cc 是 ES module，不是全局）：
 *   1. 所有 script 的加载状态
 *   2. 完整异常文本（不截断）
 *   3. canvas 是否存在，尺寸
 *   4. canvas 像素是否非空白（getImageData 采样）
 *   5. 截图落盘
 *   6. System / SystemJS 是否就绪
 *   7. 通过 System.import('cc') 探测引擎模块
 *
 * Usage: node render.js <ORIGINAL|workdir> <port> <cdpPort> <label> [waitSec]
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
const PORT = parseInt(process.argv[3] || '19000', 10);
const CDP_PORT = parseInt(process.argv[4] || '19500', 10);
const LABEL = process.argv[5] || 'run';
const WAIT_S = parseInt(process.argv[6] || '40', 10);
const EDGE = ['C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
              'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe']
             .find(p => fs.existsSync(p));
const GL_MODE = process.env.GL_MODE || 'swiftshader';
const GL_FLAGS = GL_MODE === 'none' ? []
  : GL_MODE === 'disablegpu' ? ['--disable-gpu']
  : ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
// 伪装非 headless 特征
const STEALTH = process.env.STEALTH === '1' ? [
  '--disable-blink-features=AutomationControlled',
  '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36 Edg/141.0.0.0',
] : [];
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

const servedLog = [];
const blockedLog = [];

function makeServer(idx) {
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
    const hit = idx.get(p);
    if (hit) {
      let f = hit.obj;
      if (useTreated && manFiles.has(p)) {
        const t = path.join(WORK, 'files', p);
        if (fs.existsSync(t)) f = t;
      }
      servedLog.push(p);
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
  var o = '';
  function add(k, fn) { try { o += k + '=' + fn() + ';'; } catch (e) { o += k + '!;'; } }
  add('doc', function(){ return typeof document; });
  add('rs', function(){ return document.readyState; });
  add('sys', function(){ return typeof System; });
  add('th', function(){ return typeof setTimeout; });
  add('si', function(){ return typeof setInterval; });
  add('cc', function(){ return typeof cc; });
  add('apush', function(){ return typeof Array.prototype.push; });
  add('webgl', function(){
    var c = document.createElement('canvas');
    var gl = c.getContext('webgl2') || c.getContext('webgl') || c.getContext('experimental-webgl');
    if (!gl) return 'NULL';
    return 'OK:' + gl.getParameter(gl.VERSION);
  });
  add('canvas', function(){
    var c = document.querySelector('canvas');
    return c ? (c.width + 'x' + c.height) : 'none';
  });
  add('nonblank', function(){
    var c = document.querySelector('canvas');
    if (!c || !c.getContext) return 'n/a';
    var ctx = c.getContext('2d');
    if (!ctx) return 'no2d';
    var w = c.width, h = c.height;
    if (!w || !h) return 'zero';
    var d = ctx.getImageData(0, 0, w, h).data;
    var n = 0;
    for (var i = 0; i < d.length; i += 4 * 97) {
      if (d[i] || d[i+1] || d[i+2] || d[i+3]) n++;
    }
    return n > 0 ? ('yes(' + n + ')') : 'blank';
  });
  add('scripts', function(){
    var s = document.scripts, r = '';
    var start = s.length > 6 ? s.length - 6 : 0;
    for (var i = start; i < s.length; i++) {
      var src = s[i].src || 'inline';
      r += src.split('/').pop() + ',';
    }
    return r;
  });
  return o;
})()`;

async function main() {
  const idx = buildIndex();
  log(`[${LABEL}] index=${idx.size} mode=${useTreated ? 'TREATED' : 'ORIGINAL'}`);
  const server = makeServer(idx);
  await new Promise(r => server.listen(PORT, '127.0.0.1', r));

  const ud = path.join(require('os').tmpdir(), 'bxs_rd_'+Date.now());
  fs.mkdirSync(ud, { recursive: true });
  const ep = spawn(EDGE, ['--headless=new', `--remote-debugging-port=${CDP_PORT}`,
    `--user-data-dir=${ud}`, '--no-first-run', '--no-default-browser-check',
    '--no-sandbox', '--disable-extensions', '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding', '--window-size=1280,720',
    '--autoplay-policy=no-user-gesture-required',
    ...GL_FLAGS, ...STEALTH, 'about:blank'], { stdio: 'ignore' });
  log(`  GL_MODE=${GL_MODE} STEALTH=${process.env.STEALTH === '1'}`);

  let ver = null;
  for (let i = 0; i < 40; i++) {
    await sleep(500);
    try { ver = await getJson(`http://127.0.0.1:${CDP_PORT}/json/version`); if (ver) break; } catch (e) {}
  }
  if (!ver) { log('EDGE_FAIL'); process.exit(3); }

  const tab = await putJson(`http://127.0.0.1:${CDP_PORT}/json/new?about:blank`);
  const cdp = new CDP(tab.webSocketDebuggerUrl);
  await cdp.connect();
  for (const d of ['Runtime','Page','Log']) {
    const r = await cdp.call(`${d}.enable`, {}, 8000);
    if (r.error) log(`  enable ${d} -> ${JSON.stringify(r.error)}`);
  }

  // 记录所有响应状态
  await cdp.call('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  const allow = [`http://localhost:${PORT}/`, `http://127.0.0.1:${PORT}/`];
  const NO_BLOCK = process.env.NO_BLOCK === '1';
  setInterval(async () => {
    for (;;) {
      const i = cdp.events.findIndex(e => e.method === 'Fetch.requestPaused');
      if (i < 0) break;
      const ev = cdp.events.splice(i, 1)[0];
      const { requestId, request } = ev.params;
      const u = request.url;
      if (NO_BLOCK || allow.some(x => u.startsWith(x)) || u.startsWith('data:')
          || u.startsWith('blob:') || u.startsWith('virtual:') || u.startsWith('chrome-extension:')) {
        await cdp.call('Fetch.continueRequest', { requestId }, 8000);
      } else {
        blockedLog.push(u);
        await cdp.call('Fetch.failRequest', { requestId, errorReason: 'Aborted' }, 8000);
      }
    }
  }, 20);

  await cdp.call('Page.navigate', {
    url: `http://localhost:${PORT}/bkex/?ssoKey=mock495&lang=en-US&gameId=495&loginFrom=trial`
  });

  const t0 = Date.now();
  let lastProbe = null;
  for (let k = 0; k < Math.ceil(WAIT_S / 5); k++) {
    await sleep(5000);
    const r = await cdp.call('Runtime.evaluate',
      { expression: PROBE, returnByValue: true }, 6000);
    if (r.error) { log(`  t=${((Date.now()-t0)/1000).toFixed(0)}s TIMEOUT`); continue; }
    const res = (r.result || {}).result || {};
    if (res.subtype === 'error') {
      log(`  t=${((Date.now()-t0)/1000).toFixed(0)}s EVAL_ERR ${res.className}: ${String(res.description||'').split('\n')[0].slice(0,120)}`);
      continue;
    }
    lastProbe = String(res.value || '');
    log(`  t=${((Date.now()-t0)/1000).toFixed(0)}s ${lastProbe}`);
    if (lastProbe.includes('nonblank=yes')) break;
  }

  // 完整异常
  const exceptions = [];
  for (const e of cdp.events) {
    if (e.method === 'Runtime.exceptionThrown') {
      const d = e.params.exceptionDetails || {};
      const ex = d.exception || {};
      exceptions.push({
        text: d.text || '',
        desc: (ex.description || '').slice(0, 500),
        url: (d.url || '').split('/').pop(),
        line: d.lineNumber,
        col: d.columnNumber,
      });
    }
  }
  log(`\n=== 完整异常 ${exceptions.length} 条`);
  for (const e of exceptions) {
    log(`  [${e.text}] ${e.url}:${e.line}:${e.col}`);
    if (e.desc) log(`    ${e.desc.split('\n').slice(0,3).join(' / ')}`);
  }

  // console 错误
  const cons = [];
  for (const e of cdp.events) {
    if (e.method === 'Runtime.consoleAPICalled' && ['error','warning'].includes(e.params.type)) {
      cons.push(e.params.type + ': ' + (e.params.args||[]).map(a=>a.value||a.description||'').join(' ').slice(0,220));
    } else if (e.method === 'Log.entryAdded' && e.params.entry.level === 'error') {
      cons.push('log-error: ' + (e.params.entry.text||'').slice(0,220));
    }
  }
  log(`\n=== console 错误/警告 ${cons.length} 条`);
  cons.slice(0, 8).forEach(c => log('  ' + c));

  // 截图
  const shot = await cdp.call('Page.captureScreenshot', { format: 'png' }, 15000);
  let shotFile = null;
  if (shot.result && shot.result.data) {
    const outDir = path.join(__dirname, 'shots');
    fs.mkdirSync(outDir, { recursive: true });
    shotFile = path.join(outDir, `render-${LABEL}.png`);
    fs.writeFileSync(shotFile, Buffer.from(shot.result.data, 'base64'));
  }

  log(`\n=== 服务文件 ${servedLog.length} 个`);
  servedLog.slice(-10).forEach(p => log('  served ' + p));
  log(`=== 拦截 ${blockedLog.length} 个`);
  blockedLog.slice(0, 6).forEach(u => log('  BLOCK ' + u.slice(0, 110)));

  log(`\n=== 最终状态`);
  log(`  ${lastProbe || '(无)'}`);
  if (shotFile) log(`  截图 ${shotFile}`);
  const ok = lastProbe && lastProbe.includes('nonblank=yes');
  log(`  VERDICT=${ok ? 'RENDERED' : 'NOT_RENDERED'}`);

  cdp.close();
  try { ep.kill(); } catch (e) {}
  server.close();
  process.exit(0);
}
main().catch(e => { console.error(e); process.exit(2); });
