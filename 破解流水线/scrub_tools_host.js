const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';
const TOOLS = path.join(W, 'tools');

const HOST_MAP = [
  ['casino-wbgame.jiligames.com', 'assets.build.internal'],
  ['jiliv3.southasiabp.online', 'assets2.build.internal'],
  ['test-wbgame.jlfafafa1.com', 'ci.build.internal'],
  ['uat-wbwebapi.jlfafafa2.com', 'api.build.internal'],
  ['uat-wbwebapi.jlfafafa1.com', 'api.build.internal'],
  ['uat-wbslot-fd.jlfafafa1.com', 'ws.build.internal'],
  ['www.googletagmanager.com', 'gtm.build.internal'],
  ['notification.jscrambler.com', 'notify.build.internal'],
  ['jiligames.com', 'build.internal'],
  ['jlfafafa1.com', 'build.internal'],
];

let touched = [];
for (const f of fs.readdirSync(TOOLS)) {
  if (!f.endsWith('.js')) continue;
  const p = path.join(TOOLS, f);
  let t = fs.readFileSync(p, 'utf8');
  const before = t;
  for (const [from, to] of HOST_MAP) t = t.split(from).join(to);
  if (t !== before) { fs.writeFileSync(p, t, 'utf8'); touched.push(f); }
}
console.log(`改了 ${touched.length} 个: ${touched.join(', ')}`);

const BAD = ['jiligames', 'southasiabp', 'jlfafafa', 'jscrambler', 'googletagmanager'];
const hits = [];
for (const f of fs.readdirSync(TOOLS)) {
  if (!f.endsWith('.js')) continue;
  const t = fs.readFileSync(path.join(TOOLS, f), 'utf8');
  for (const b of BAD) if (t.includes(b)) hits.push(`${f}: ${b}`);
}
console.log(`\n残留 ${hits.length}:`);
for (const h of hits) console.log('  ' + h);

// 语法自检
const cp = require('child_process');
const bad = [];
for (const f of fs.readdirSync(TOOLS)) {
  if (!f.endsWith('.js')) continue;
  const r = cp.spawnSync(process.execPath, ['--check', path.join(TOOLS, f)], { encoding: 'utf8' });
  if (r.status !== 0) bad.push(f + ': ' + (r.stderr || '').split('\n')[0].slice(0, 70));
}
console.log(`\n语法: ${bad.length ? 'FAIL\n  ' + bad.join('\n  ') : 'PASS'}`);
