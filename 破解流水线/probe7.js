/**
 * probe7: 探针表达式不使用任何全局构造函数（String/JSON/Array 等都可能被删）。
 * 只用手写字符串拼接 + 基础字面量。
 * Usage: node probe7.js <ORIGINAL|workdir> <port> <cdpPort> <label> [waitSec]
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
const PORT = parseInt(process.argv[3] || '18850', 10);
const CDP_PORT = parseInt(process.argv[4] || '19360', 10);
const LABEL = process.argv[5] || 'run';
const WAIT_S = parseInt(process.argv[6] || '60', 10);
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

const blocked = [];
const served = [];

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
      const page = path.join(BASE,'games',String(GID),'page.html');
      res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});
      res.end(fs.readFileSync(page)); return; }
    const hit = idx.get(p);
    if (hit) {
      let f = hit.obj;
      if (useTreated && manFiles.has(p)) {
        const t = path.join(WORK, 'files', p);
        if (fs.existsSync(t)) f = t;
      }
      served.push(p);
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
  constructor(wsUrl) { this.wsUrl = wsUrl; this.id = 0; this.pending = new Map(); this.events = []; this.ctxId = null; }
  async connect() {
    this.ws = new WebSocket(this.wsUrl, { perMessageDeflate: false, maxPayload: 256*1024*1024 });
    await new Promise((res, rej) => { this.ws.once('open', res); this.ws.once('error', rej); });
    this.ws.on('message', (data) => {
      let m; try { m = JSON.parse(data.toString()); } catch (e) { return; }
      if (m.id && this.pending.has(m.id)) { this.pending.get(m.id)(m); this.pending.delete(m.id); }
      else if (m.method) {
        this.events.push(m);
        if (m.method === 'Runtime.executionContextCreated') {
          const c = m.params.context;
          if (c && c.auxData && c.auxData.isDefault) this.ctxId = c.id;
        }
      }
    });
  }
  call(method, params, timeoutMs) {
    const id = ++this.id;
    return new Promise((resolve) => {
      const timer = setTimeout(() => {
        if (this.pending.has(id)) { this.pending.delete(id); resolve({ error: 'timeout', method }); }
      }, timeoutMs || 8000);
      this.pending.set(id, (m) => { clearTimeout(timer); resolve(m); });
      try { this.ws.send(JSON.stringify({ id, method, params: params || {} })); }
      catch (e) { clearTimeout(timer); resolve({ error: String(e) }); }
    });
  }
  close() { try { this.ws.close(); } catch (e) {} }
}

// 只用手写拼接，不调用 String / JSON / Array / Object 任何全局方法
const PROBE_EXPR = `(function(){
  var out = '';
  try { out += 'href=' + ('' + location.href).slice(0,60) + ';'; } catch(e) { out += 'href=?;'; }
  try { out += 'doc=' + (typeof document) + ';'; } catch(e) { out += 'doc=?;'; }
  try { out += 'raf=' + (window.__raf||0) + ';'; } catch(e) { out += 'raf=?;'; }
  try { out += 'cc=' + (typeof window.cc) + ';'; } catch(e) { out += 'cc=?;'; }
  try { out += 'sys=' + (typeof window.System) + ';'; } catch(e) { out += 'sys=?;'; }
  try {
    var c = document.querySelector('canvas');
    out += 'canvas=' + (c ? (c.width + 'x' + c.height) : 'none') + ';';
  } catch(e) { out += 'canvas=?;'; }
  try { out += 'rs=' + document.readyState + ';'; } catch(e) { out += 'rs=?;'; }
  try {
    var pm = window.performance && window.performance.memory;
    out += 'mem=' + (pm ? Math.round(pm.usedJSHeapSize/1048576) : -1) + 'MB;';
  } catch(e) { out += 'mem=?;'; }
  try {
    var cc = window.cc;
    if (cc && cc.director && typeof cc.director.getScene === 'function') {
      var s = cc.director.getScene();
      out += 'scene=' + (s ? ('' + s.name) : 'null') + ';';
      if (s) {
        var n = 0, q = [s];
        while (q.length) { var x = q.pop(); if (!x) continue; n++; if (x.children) q.push.apply(q, x.children); }
        out += 'nodes=' + n + ';';
      }
    } else { out += 'scene=n/a;'; }
  } catch(e) { out += 'scene=?;'; }
  try {
    var er = window.__errors;
    if (er && er.length) {
      out += 'errs=';
      for (var i = 0; i < er.length && i < 4; i++) out += '[' + ('' + er[i]).slice(0,90) + ']';
      out += ';';
    } else { out += 'errs=none;'; }
  } catch(e) { out += 'errs=?;'; }
  return out;
})()`;

async function main() {
  const idx = buildIndex();
  log(`[${LABEL}] index=${idx.size} mode=${useTreated ? 'TREATED' : 'ORIGINAL'}`);
  const server = makeServer(idx);
  await new Promise(r=>server.listen(PORT,'127.0.0.1',r));

  const ud = path.join(require('os').tmpdir(), 'bxs_p7_'+Date.now());
  fs.mkdirSync(ud,{recursive:true});
  const ep = spawn(EDGE,['--headless=new',`--remote-debugging-port=${CDP_PORT}`,
    `--user-data-dir=${ud}`,'--no-first-run','--no-default-browser-check','--disable-gpu',
    '--no-sandbox','--disable-extensions','--disable-background-timer-throttling',
    '--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows',
    '--window-size=1280,720','--autoplay-policy=no-user-gesture-required',
    'about:blank'],{stdio:'ignore'});

  let ver=null;
  for(let i=0;i<40;i++){ await new Promise(r=>setTimeout(r,500));
    try{ ver=await getJson(`http://127.0.0.1:${CDP_PORT}/json/version`); if(ver) break; }catch(e){} }
  if(!ver){ log('EDGE_FAIL'); process.exit(3); }

  const tab = await putJson(`http://127.0.0.1:${CDP_PORT}/json/new?about:blank`);
  const cdp = new CDP(tab.webSocketDebuggerUrl);
  await cdp.connect();
  for (const d of ['Runtime','Page','Log']) {
    const r = await cdp.call(`${d}.enable`, {}, 8000);
    if (r.error) log(`  enable ${d} -> ${JSON.stringify(r.error)}`);
  }

  const chk = await cdp.call('Runtime.evaluate',{expression:'1+1',returnByValue:true},5000);
  log(`  channel=${(chk.result&&chk.result.result&&chk.result.result.value===2)?'OK':'FAIL'}`);

  // 注入探针：同样只用基本运算，避免依赖 String
  await cdp.call('Page.addScriptToEvaluateOnNewDocument', { source: `
    window.__raf=0; window.__errors=[];
    (function(){try{var o=window.requestAnimationFrame;
      window.requestAnimationFrame=function(cb){window.__raf++;return o.call(window,cb);};}catch(e){}})();
    (function(){try{window.addEventListener('error',function(e){
      try{window.__errors[window.__errors.length] = (''+e.message)+' @'+(''+e.filename).split('/').pop()+':'+e.lineno;}
      catch(x){}});}catch(e){}})();
    (function(){try{window.addEventListener('unhandledrejection',function(e){
      try{window.__errors[window.__errors.length] = 'REJECT:'+(''+e.reason).slice(0,100);}catch(x){}});}catch(e){}})();
  `});

  await cdp.call('Fetch.enable',{patterns:[{urlPattern:'*'}]});
  const allow = [`http://localhost:${PORT}/`,`http://127.0.0.1:${PORT}/`];
  const NO_BLOCK = process.env.NO_BLOCK === '1';
  setInterval(async ()=>{
    for(;;){
      const i = cdp.events.findIndex(e=>e.method==='Fetch.requestPaused');
      if(i<0) break;
      const ev = cdp.events.splice(i,1)[0];
      const {requestId, request} = ev.params;
      const u = request.url;
      if (NO_BLOCK || allow.some(x=>u.startsWith(x)) || u.startsWith('data:') || u.startsWith('blob:')
          || u.startsWith('virtual:') || u.startsWith('chrome-extension:')) {
        await cdp.call('Fetch.continueRequest',{requestId},8000);
      } else {
        blocked.push(u);
        await cdp.call('Fetch.failRequest',{requestId,errorReason:'Aborted'},8000);
      }
    }
  },20);

  await cdp.call('Page.navigate',{url:`http://localhost:${PORT}/bkex/?ssoKey=mock495&lang=en-US&gameId=495&loginFrom=trial`});

  const t0 = Date.now();
  let best = null, okCount = 0, timeouts = 0, errsSeen = 0;
  for (let k = 0; k < Math.ceil(WAIT_S/5); k++) {
    await new Promise(r=>setTimeout(r,5000));
    const params = { expression: PROBE_EXPR, returnByValue: true };
    const r = await cdp.call('Runtime.evaluate', params, 6000);
    if (r.error) { timeouts++; log(`  t=${((Date.now()-t0)/1000).toFixed(0)}s EVAL_TIMEOUT`); continue; }
    const res = (r.result || {}).result || {};
    if (res.subtype === 'error') {
      errsSeen++;
      log(`  t=${((Date.now()-t0)/1000).toFixed(0)}s EVAL_ERR ${res.className}: ${String(res.description||'').split('\n')[0].slice(0,150)}`);
      continue;
    }
    const v = res.value;
    if (typeof v !== 'string') { log(`  t= UNEXPECTED ${JSON.stringify(res).slice(0,180)}`); continue; }
    okCount++;
    const rafM = v.match(/raf=(\d+)/);
    const nodesM = v.match(/nodes=(\d+)/);
    const sceneM = v.match(/scene=([^;]+)/);
    const o = { raf: rafM ? parseInt(rafM[1],10) : 0,
                nodes: nodesM ? parseInt(nodesM[1],10) : 0,
                scene: sceneM ? sceneM[1] : null, raw: v };
    if (!best || o.nodes > best.nodes) best = o;
    log(`  t=${((Date.now()-t0)/1000).toFixed(0)}s ${v.slice(0,220)}`);
    if (o.nodes > 0 && o.raf > 30) break;
  }

  const errs = [];
  for (const e of cdp.events) {
    if (e.method==='Runtime.exceptionThrown') {
      const d = e.params.exceptionDetails||{};
      errs.push((((d.exception||{}).description)||d.text||'').split('\n').slice(0,2).join(' | ').slice(0,200));
    }
  }

  const shot = await cdp.call('Page.captureScreenshot',{format:'png'},10000);
  let shotFile = null;
  if (shot.result && shot.result.data) {
    const outDir = path.join(__dirname, 'shots');
    fs.mkdirSync(outDir,{recursive:true});
    shotFile = path.join(outDir, `p7-${LABEL}.png`);
    fs.writeFileSync(shotFile, Buffer.from(shot.result.data,'base64'));
  }

  log('');
  log(`RESULT ${LABEL}: samples_ok=${okCount} eval_timeout=${timeouts} eval_err=${errsSeen}`);
  if (best) log(`  best_raw: ${best.raw.slice(0,300)}`);
  log(`  page_exceptions=${errs.length}`);
  errs.slice(0,5).forEach(e=>log('    '+e));
  log(`  served=${served.length} blocked=${blocked.length}`);
  blocked.slice(0,4).forEach(u=>log('    BLOCK '+u.slice(0,100)));
  if (shotFile) log(`  shot=${shotFile}`);
  const verdict = (best && best.nodes > 0) ? 'ENTERED_SCENE'
    : (best && best.raf > 0) ? 'RUNNING_NO_SCENE'
    : (okCount > 0) ? 'LOADED_ONLY' : 'NO_RESPONSE';
  log(`  VERDICT=${verdict}`);

  cdp.close();
  try { ep.kill(); } catch(e) {}
  server.close();
  process.exit(0);
}
main().catch(e=>{console.error(e);process.exit(2);});
