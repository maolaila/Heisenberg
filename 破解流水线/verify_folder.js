const fs = require('fs');
const path = require('path');
const OUT = 'D:\\bxs495';

function walk(d, out = []) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p, out); else out.push(p);
  }
  return out;
}

const files = walk(OUT);
console.log(`=== ${OUT} 共 ${files.length} 个文件\n`);

// 按顶层分组
const groups = new Map();
for (const f of files) {
  const rel = path.relative(OUT, f).replace(/\\/g, '/');
  const top = rel.includes('/') ? rel.split('/')[0] : '(root)';
  if (!groups.has(top)) groups.set(top, []);
  groups.get(top).push({ rel, size: fs.statSync(f).size });
}

for (const [g, list] of [...groups].sort()) {
  const total = list.reduce((s, x) => s + x.size, 0);
  console.log(`--- ${g}  (${list.length} 个, ${(total/1024).toFixed(1)} KB)`);
  for (const x of list.sort((a,b)=>a.rel.localeCompare(b.rel)).slice(0, 30)) {
    console.log(`    ${x.rel.replace(g + '/', '').padEnd(52)} ${String(x.size).padStart(9)}`);
  }
  if (list.length > 30) console.log(`    ... 还有 ${list.length-30} 个`);
  console.log('');
}

// 关键检查
console.log('=== 关键检查');
const checks = [
  ['START-HERE.md', '任务入口'],
  ['FACTS.md', '技术事实'],
  ['OPEN-PROBLEM.md', '当前卡点'],
  ['CHECKLIST.md', '逐项对照'],
  ['HOWTO.md', '复现命令'],
  ['inventory/js-files.json', 'JS 清单'],
  ['inventory/versions.json', '版本清单'],
  ['code/render3.js', '主验证器'],
  ['code/unflag.js', '去自毁'],
  ['code/fix_u3e.js', '去启动停顿'],
  ['code/fix_trap2.js', '访问器修正'],
  ['processed/manifest.json', '处理清单'],
];
for (const [rel, desc] of checks) {
  const p = path.join(OUT, rel);
  const ok = fs.existsSync(p);
  console.log(`  ${ok ? 'OK  ' : 'MISS'} ${rel.padEnd(34)} ${desc}`);
}

// processed 文件数
const procDir = path.join(OUT, 'processed');
const NEED = ['bkex/assets/main/index.83574.js','bkex/assets/game/index.75181.js',
  'aeon/3.8/web-mobile/src/chunks/bundle.45ecb.js',
  'aeon/3.8/web-mobile/assets/aeon-script/index.1be1b.js','commom_v3_1.0.10.js'];
console.log('\n=== processed/ 覆盖');
let miss = 0;
for (const rel of NEED) {
  const p = path.join(procDir, rel);
  const ok = fs.existsSync(p);
  if (!ok) miss++;
  console.log(`  ${ok ? 'OK  ' : 'MISS'} ${rel}${ok ? '  ' + fs.statSync(p).size + ' B' : ''}`);
}
console.log(`  ${NEED.length - miss}/${NEED.length}`);

// source 覆盖
console.log('\n=== source/ 覆盖');
let smiss = 0;
for (const rel of NEED) {
  const p = path.join(OUT, 'source', rel);
  const ok = fs.existsSync(p);
  if (!ok) smiss++;
  console.log(`  ${ok ? 'OK  ' : 'MISS'} ${rel}`);
}
console.log(`  ${NEED.length - smiss}/${NEED.length}`);
