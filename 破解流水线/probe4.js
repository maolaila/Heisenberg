/**
 * probe4: 完全绕过 CDP evaluate。
 *   注入探针脚本，由页面自己定期 POST 状态到本地服务器。
 *   这样即使 DevTools 协议通道有问题，也能拿到真实运行状态。
 * 用法: node probe4.js <workdir> <port> <cdpPort> <label>
 */
const fs = require('fs');
const http = require('http');
const path = require('path');
const url = require('url');
const crypto = require('crypto');
const { spawn } = require('child_process');

const GID = 495;
const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const WORK = process.argv[2];
const PORT = parseInt(process.argv[3] || '18800', 10);
const CDP_PORT = parseInt(process.argv[4] || '19310', 10);
const LABEL = process.argv[5] || path.basename(WORK);
const WAIT_S = parseInt(process.env.WAIT_S || '60', 10);
const EDGE = ['C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
              'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe']
             .find(p => fs.existsSync(p));
const log = (...a) => console.log(...a);

const manFiles = new Map();
if (fs.existsSync(path.join(WORK, 'manifest.json'))) {
  const man = JSON.parse(fs.readFileSync(path.join(WORK, 'manifest.json'), 'utf8'));
  for (const f of (man.files || [])) manFiles.set(f.path, f);
}
const USE_TREATED = fs.existsSync(path.join(WORK, 'files'));

// 页面回报的状态
const reports = [];
const consoleLogs = [];
const blocked = [];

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

const PROBE_SRC = `
window.__raf=0; window.__errors=[]; window.__t0=Date.now();
(function(){
  var o=window.requestAnimationFrame;
  window.requestAnimationFrame=function(cb){window.__raf++;return o.call(window,cb);};
})();
window.addEventListener('error', function(e){
  try{ window.__errors.push(String(e.message)+' @ '+(e.filename||'').split('/').pop()+':'+e.lineno); }catch(x){}
});
window.addEventListener('unhandledrejection', function(e){
  try{ window.__errors.push('REJECT: '+String(e.reason).slice(0,160)); }catch(x){}
});
setInterval(function(){
  var st = {};
  try{ st.raf = window.__raf; }catch(e){}
  try{ st.cc = typeof window.cc; }catch(e){}
  try{
    if (window.cc && window.cc.director && window.cc.director.getScene){
      var s = window.cc.director.getScene();
      st.scene = s ? s.name : null;
      if (s) { var n=0,w=[s]; while(w.length){var x=w.pop(); if(!x)continue; n++; if(x.children)w.push.apply(w,x.children);} st.nodes=n; }
    }
  }catch(e){ st.sceneErr = String(e).slice(0,80); }
  try{ st.canvas = !!document.querySelector('canvas'); }catch(e){}
  try{ st.rs = document.readyState; }catch(e){}
  try{ st.mem = (performance.memory||{}).usedJSHeapSize||0; }catch(e){}
  try{ st.errs = (window.__errors||[]).slice(0,5); }catch(e){}
  try{ st.up = Math.round((Date.now()-window.__t0)/1000); }catch(e){}
  try{
    var x = new XMLHttpRequest();
    x.open('POST','/__probe',true);
    x.setRequestHeader('Content-Type','application/json');
    x.send(JSON.stringify(st));
  }catch(e){}
}, 3000);
`;

function makeServer(idx) {
  return http.createServer((req, res) => {
    const u = url.parse(req.url, true);
    let p = decodeURIComponent(u.pathname).replace(/^\/+/, '');

    if (u.pathname === '/__probe') {
      let b = ''; req.on('data', c => b += c);
      req.on('end', () => {
        try { reports.push(JSON.parse(b)); } catch (e) {}
        res.writeHead(204, {'Access-Control-Allow-Origin': '*'});
        res.end();
      });
      return;
    }
    if (u.pathname === '/__console') {
      let b = ''; req.on('data', c => b += c);
      req.on('end', () => {
        try { consoleLogs.push(JSON.parse(b)); } catch (e) {}
        res.writeHead(204, {'Access-Control-Allow-Origin': '*'});
        res.end();
      });
      return;
    }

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
      let page = fs.readFileSync(path.join(BASE,'games',String(GID),'page.html'), 'utf8');
      // 注入探针（放在最前，保证早于引擎脚本）
      page = page.replace(/<head>/i, '<head>\n<script>' + PROBE_SRC + '</script>\n');
      res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});
      res.end(page); return; }
    const hit = idx.get(p);
    if (hit) {
      let f = hit.obj;
      if (USE_TREATED && manFiles.has(p)) {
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

function cdpConnector(wsUrl) {
  const net = require('net');
  const u = new URL(wsUrl);
  const st = { sock:null, buf:Buffer.alloc(0), id:0, events:[], pending:new Map() };
  st.connect = () => new Promise((resolve, reject) => {
    const s = net.createConnection({host:u.hostname, port:u.port||80}, () => {
      const key = crypto.randomBytes(16).toString('base64');
      s.write(`GET ${u.pathname}${u.search||''} HTTP/1.1\r\nHost: ${u.host}\r\nUpgrade: websocket\r\n` +
              `Connection: Upgrade\r\nSec-WebSocket-Key: ${key}\r\nSec-WebSocket-Version: 13\r\n\r\n`);
    });
    let acc = Buffer.alloc(0);
    s.on('data', function onHand(d) {
      acc = Buffer.concat([acc, d]);
      const i = acc.indexOf('\r\n\r\n');
      if (i < 0) return;
      const head = acc.slice(0,i).toString();
      s.removeListener('data', onHand);
      if (!head.includes('101')) return reject(new Error(head.slice(0,120)));
      st.buf = acc.slice(i+4); st.sock = s;
      s.on('data', x => { st.buf = Buffer.concat([st.buf, x]); st.drain(); });
      st.drain(); resolve();
    });
    s.on('error', reject);
  });
  st.drain = () => {
    for (;;) {
      if (st.buf.length < 2) return;
      const b2 = st.buf[1];
      let len = b2 & 0x7f, off = 2;
      if (len===126) { if(st.buf.length<4) return; len=st.buf.readUInt16BE(2); off=4; }
      else if (len===127) { if(st.buf.length<10) return; len=Number(st.buf.readBigUInt64BE(2)); off=10; }
      if (st.buf.length < off+len) return;
      const pl = st.buf.slice(off, off+len);
      st.buf = st.buf.slice(off+len);
      try {
        const m = JSON.parse(pl.toString());
        if (m.id && st.pending.has(m.id)) { st.pending.get(m.id)(m); st.pending.delete(m.id); }
        else if (m.method) st.events.push(m);
      } catch(e) {}
    }
  };
  st.call = (method, params, t) => new Promise((resolve) => {
    const id = ++st.id;
    const data = Buffer.from(JSON.stringify({id, method, params:params||{}}));
    const mask = crypto.randomBytes(4);
    const masked = Buffer.from(data.map((b,i)=>b^mask[i%4]));
    let hdr;
    if (data.length<126) hdr = Buffer.from([0x81,0x80|data.length]);
    else if (data.length<65536) { hdr=Buffer.alloc(4); hdr[0]=0x81; hdr[1]=0x80|126; hdr.writeUInt16BE(data.length,2); }
    else { hdr=Buffer.alloc(10); hdr[0]=0x81; hdr[1]=0x80|127; hdr.writeBigUInt64BE(BigInt(data.length),2); }
    st.pending.set(id, resolve);
    st.sock.write(Buffer.concat([hdr, mask, masked]));
    setTimeout(()=>{ if (st.pending.has(id)) { st.pending.delete(id); resolve({error:'timeout',method}); } }, t||5000);
  });
  return st;
}

const getJson = (u) => new Promise((res,rej)=>http.get(u,r=>{let d='';r.on('data',c=>d+=c);
  r.on('end',()=>{try{res(JSON.parse(d))}catch(e){rej(e)}})}).on('error',rej));
const putJson = (u) => new Promise((res,rej)=>{const q=http.request(u,{method:'PUT'},r=>{
  let d='';r.on('data',c=>d+=c);r.on('end',()=>{try{res(JSON.parse(d))}catch(e){res({})}})});
  q.on('error',rej);q.end();});

async function main() {
  const idx = buildIndex();
  log(`[${LABEL}] 索引 ${idx.size} ${USE_TREATED ? 'TREATED' : 'CONTROL'}`);
  const server = makeServer(idx);
  await new Promise(r=>server.listen(PORT,'127.0.0.1',r));

  const ud = path.join(require('os').tmpdir(), 'bxs_p4_'+Date.now());
  fs.mkdirSync(ud,{recursive:true});
  const ep = spawn(EDGE,['--headless=new',`--remote-debugging-port=${CDP_PORT}`,
    `--user-data-dir=${ud}`,'--no-first-run','--no-default-browser-check','--disable-gpu',
    '--no-sandbox','--disable-extensions','--disable-background-timer-throttling',
    '--disable-renderer-backgrounding','--autoplay-policy=no-user-gesture-required',
    'about:blank'],{stdio:'ignore'});

  let ver=null;
  for(let i=0;i<40;i++){ await new Promise(r=>setTimeout(r,500));
    try{ ver=await getJson(`http://127.0.0.1:${CDP_PORT}/json/version`); if(ver) break; }catch(e){} }
  if(!ver){ log(`${LABEL}: EDGE_FAIL`); process.exit(3); }

  const tab = await putJson(`http://127.0.0.1:${CDP_PORT}/json/new?about:blank`);
  const cdp = cdpConnector(tab.webSocketDebuggerUrl);
  await cdp.connect();
  await cdp.call('Runtime.enable'); await cdp.call('Page.enable'); await cdp.call('Log.enable');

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
        blocked.push(u);
        await cdp.call('Fetch.failRequest',{requestId,errorReason:'Aborted'},8000);
      }
    }
  },25);

  await cdp.call('Page.navigate',{url:`http://localhost:${PORT}/bkex/?ssoKey=mock495&lang=en-US&gameId=495&loginFrom=trial`});

  // 等页面自己回报
  await new Promise(r=>setTimeout(r, WAIT_S*1000));

  log(`  收到回报 ${reports.length} 条，拦截外网 ${blocked.length} 条`);
  if (reports.length) {
    const first = reports[0], last = reports[reports.length-1];
    log(`  首条: ${JSON.stringify(first).slice(0,220)}`);
    log(`  末条: ${JSON.stringify(last).slice(0,260)}`);
    const rafGrow = (last.raf||0) - (first.raf||0);
    const canvasAny = reports.some(r => r.canvas);
    const ccAny = reports.some(r => r.cc === 'object');
    const scenes = [...new Set(reports.map(r=>r.scene).filter(Boolean))];
    log(`  >>> ${LABEL}: raf增长=${rafGrow} canvas=${canvasAny} cc=${ccAny} scenes=${JSON.stringify(scenes)}`);
    log(`  >>> 判定: ${(rafGrow > 10) ? '进主循环' : '未进主循环'}, ${canvasAny?'有canvas':'无canvas'}, ${scenes.length?'场景='+scenes.join('/'):'无场景'}`);
  } else {
    log(`  >>> ${LABEL}: 页面未回调（主线程可能被占死）`);
  }

  // 从 CDP 抓异常
  const errs = [];
  for (const e of cdp.events) {
    if (e.method==='Runtime.exceptionThrown') {
      const d = e.params.exceptionDetails||{};
      errs.push((((d.exception||{}).description)||d.text||'').split('\n').slice(0,2).join(' | ').slice(0,220));
    }
  }
  log(`  CDP 异常 ${errs.length}`);
  errs.slice(0,5).forEach(e=>log('    '+e));

  try { ep.kill(); } catch(e) {}
  server.close();
  process.exit(0);
}
main().catch(e=>{console.error(e);process.exit(2);});
