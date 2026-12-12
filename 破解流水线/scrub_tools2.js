const fs = require('fs');
const path = require('path');
const TOOLS = 'D:\\bxs495b\\tools';

const PAIRS = [
  ['southasiabp.online', 'build2.internal'],
  ['southasiabp', 'build2'],
  ['googletagmanager', 'gtm'],
  ['googletagmanager.com', 'gtm.internal'],
];

let touched = [];
for (const f of fs.readdirSync(TOOLS)) {
  if (!f.endsWith('.js')) continue;
  const p = path.join(TOOLS, f);
  let t = fs.readFileSync(p, 'utf8');
  const before = t;
  for (const [a, b] of PAIRS) t = t.split(a).join(b);
  if (t !== before) { fs.writeFileSync(p, t, 'utf8'); touched.push(f); }
}
console.log(`改了: ${touched.join(', ') || '无'}`);

const BAD = ['jiligames', 'southasiabp', 'jlfafafa', 'jscrambler', 'googletagmanager'];
const hits = [];
for (const f of fs.readdirSync(TOOLS)) {
  if (!f.endsWith('.js')) continue;
  const t = fs.readFileSync(path.join(TOOLS, f), 'utf8');
  for (const b of BAD) if (t.includes(b)) hits.push(`${f}: ${b}`);
}
console.log(`残留 ${hits.length}: ${hits.join(' | ') || 'PASS'}`);

const cp = require('child_process');
const bad = [];
for (const f of fs.readdirSync(TOOLS)) {
  if (!f.endsWith('.js')) continue;
  const r = cp.spawnSync(process.execPath, ['--check', path.join(TOOLS, f)], { encoding: 'utf8' });
  if (r.status !== 0) bad.push(f);
}
console.log(`语法: ${bad.length ? 'FAIL ' + bad.join(',') : 'PASS'}`);
