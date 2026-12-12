const fs = require('fs');
const path = require('path');

const OUT = 'D:\\bxs495';
console.log('=== 关键检查（续）');
const checks = [
  ['inventory/js-files.json', 'JS 清单'],
  ['inventory/versions.json', '版本清单'],
  ['code/render3.js', '主验证器'],
  ['code/unflag.js', '去自毁'],
  ['code/fix_u3e.js', '去启动停顿'],
  ['code/fix_trap2.js', '访问器修正'],
  ['code/INDEX.md', '工具索引'],
  ['processed/manifest.json', '处理清单'],
  ['evidence/README.md', '证据说明'],
  ['harness/README.md', 'harness 说明'],
];
for (const [rel, desc] of checks) {
  const ok = fs.existsSync(path.join(OUT, rel));
  console.log(`  ${ok ? 'OK  ' : 'MISS'} ${rel.padEnd(34)} ${desc}`);
}

// JS 清单内容
const inv = JSON.parse(fs.readFileSync(path.join(OUT, 'inventory', 'js-files.json'), 'utf8'));
console.log(`\n=== inventory/js-files.json`);
console.log(`  total=${inv.total} needsWork=${inv.needsWork}`);
for (const f of inv.files.filter(x => x.needsWork)) {
  console.log(`  [需处理] ${f.path}`);
  console.log(`           sha=${f.sha256.slice(0,16)} bytes=${f.bytes} status=${f.status}`);
}
console.log(`  其余 ${inv.total - inv.needsWork} 个为 clean`);

// 检查 render3 是否依赖外部（相对 require）
const r3 = fs.readFileSync(path.join(OUT, 'code', 'render3.js'), 'utf8');
const reqs = [...r3.matchAll(/require\(['"]([^'"]+)['"]\)/g)].map(m => m[1]);
const builtin = ['fs','http','path','url','zlib','child_process','os','crypto','net'];
const extern = reqs.filter(r => !builtin.includes(r) && !r.startsWith('.'));
console.log(`\n=== render3.js 外部依赖: ${extern.length ? extern.join(', ') : '无（只用 Node 内置）'}`);

// 检查 BASE 路径是否硬编码（交接方换机器会坏）
const hardPaths = [];
if (r3.includes('gamehub-calc')) hardPaths.push('render3.js: gamehub-calc 硬编码');
for (const f of ['early.js','catch_at.js','track40.js','probe_l6.js','probe_l6b.js']) {
  const p = path.join(OUT, 'code', f);
  if (!fs.existsSync(p)) continue;
  const t = fs.readFileSync(p, 'utf8');
  if (t.includes('gamehub-calc')) hardPaths.push(`${f}: gamehub-calc 硬编码`);
}
console.log(`\n=== 硬编码路径检查`);
if (hardPaths.length) {
  for (const h of hardPaths) console.log(`  WARN ${h}`);
} else {
  console.log('  无');
}
