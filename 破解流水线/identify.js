/**
 * identify.js: 读出 U3 里 L$ 的真实身份，判断 1e9 循环为什么这么慢。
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
const PORT = parseInt(process.argv[3] || '18960', 10);
const CDP_PORT = parseInt(process.argv[4] || '19460', 10);
const LABEL = process.argv[5] || 'run';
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

async function main() {
  const idx = buildIndex();
  log(`[${LABEL}] index=${idx.size} mode=${useTreated ? 'TREATED' : 'ORIGINAL'}`);
  const server = makeServer(idx);
  await new Promise(r=>server.listen(PORT,'127.0.0.1',r));

  const ud = path.join(require('os').tmpdir(), 'bxs_id_'+Date.now());
  fs.mkdirSync(ud,{recursive:true});
  const ep = spawn(EDGE,['--headless=new',`--remote-debugging-port=${CDP_PORT}`,
    `--user-data-dir=${ud}`,'--no-first-run','--no-default-browser-check','--disable-gpu',
    '--no-sandbox','--disable-extensions','--disable-background-timer-throttling',
    '--disable-renderer-backgrounding','--window-size=1280,720','about:blank'],{stdio:'ignore'});

  let ver=null;
  for(let i=0;i<40;i++){ await new Promise(r=>setTimeout(r,500));
    try{ ver=await getJson(`http://127.0.0.1:${CDP_PORT}/json/version`); if(ver) break; }catch(e){} }
  if(!ver){ log('EDGE_FAIL'); process.exit(3); }

  const tab = await putJson(`http://127.0.0.1:${CDP_PORT}/json/new?about:blank`);
  const cdp = new CDP(tab.webSocketDebuggerUrl);
  await cdp.connect();
  await cdp.call('Runtime.enable');
  await cdp.call('Page.enable');
  await cdp.call('Debugger.enable');

  await cdp.call('Fetch.enable',{patterns:[{urlPattern:'*'}]});
  const allow = [`http://localhost:${PORT}/`,`http://127.0.0.1:${PORT}/`];
  setInterval(async ()=>{
    for(;;){
      const i = cdp.events.findIndex(e=>e.method==='Fetch.requestPaused');
      if(i<0) break;
      const ev = cdp.events.splice(i,1)[0];
      const {requestId, request} = ev.params;
      const u = request.url;
      if (allow.some(x=>u.startsWith(x)) || u.startsWith('data:') || u.startsWith('blob:')
          || u.startsWith('virtual:') || u.startsWith('chrome-extension:')) {
        await cdp.call('Fetch.continueRequest',{requestId},8000);
      } else {
        await cdp.call('Fetch.failRequest',{requestId,errorReason:'Aborted'},8000);
      }
    }
  },20);

  await cdp.call('Page.navigate',{url:`http://localhost:${PORT}/bkex/?ssoKey=mock495&lang=en-US&gameId=495&loginFrom=trial`});
  await new Promise(r=>setTimeout(r,10000));

  cdp.events = cdp.events.filter(e => e.method !== 'Debugger.paused');
  const p = await cdp.call('Debugger.pause', {}, 25000);
  if (p.error) { log(`pause fail`); process.exit(1); }
  await new Promise(r=>setTimeout(r,1500));
  const paused = cdp.events.find(e=>e.method==='Debugger.paused');
  if (!paused) { log('no paused'); process.exit(1); }

  const frames = paused.params.callFrames || [];
  const top = frames[0];
  log(`\n=== 栈`);
  frames.slice(0,6).forEach(f => log(`  ${(f.functionName||'anon')} @${f.location.lineNumber+1}`));

  if (top) {
    const exprs = [
      '(""+L$).slice(0,140)',
      'typeof L$',
      'L$.name',
      'L$.length',
      'L$ === Object.defineProperty',
      'L$ === Reflect.defineProperty',
      'typeof z_',
      'z_',
      'typeof G1!=="undefined"?"G1="+G1:"-"',
      'typeof S8!=="undefined"?"S8="+S8:"-"',
      'typeof s1k!=="undefined"?"s1k="+s1k:"-"',
    ];
    log(`\n=== U3 帧变量`);
    for (const e of exprs) {
      const r = await cdp.call('Debugger.evaluateOnCallFrame', {
        callFrameId: top.callFrameId, expression: e, returnByValue: true
      }, 15000);
      if (r.error) { log(`  ${e} -> ERR`); continue; }
      const res = (r.result||{}).result || {};
      const val = res.type === 'undefined' ? 'undefined'
        : ('value' in res ? String(res.value) : (res.description||res.type));
      log(`  ${e} => ${String(val).slice(0,160)}`);
    }
    // 也看 y9 帧（U3 的调用者）
    const y9 = frames[1];
    if (y9) {
      log(`\n=== 调用者帧 (${y9.functionName||'anon'}) 关键变量`);
      for (const e of ['(""+L$).slice(0,140)','typeof L2','L2 === window || L2 === document ? "global" : typeof L2','typeof z_','z_']) {
        const r = await cdp.call('Debugger.evaluateOnCallFrame', {
          callFrameId: y9.callFrameId, expression: e, returnByValue: true
        }, 15000);
        if (r.error) { log(`  ${e} -> ERR`); continue; }
        const res = (r.result||{}).result || {};
        const val = res.type === 'undefined' ? 'undefined'
          : ('value' in res ? String(res.value) : (res.description||res.type));
        log(`  ${e} => ${String(val).slice(0,160)}`);
      }
    }
  }

  await cdp.call('Debugger.resume', {}, 12000);
  cdp.close();
  try { ep.kill(); } catch(e) {}
  server.close();
  process.exit(0);
}
main().catch(e=>{console.error(e);process.exit(2);});
