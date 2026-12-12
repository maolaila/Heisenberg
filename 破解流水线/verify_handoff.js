const fs = require('fs');
const path = require('path');
const H = 'D:\\work-jobs\\bxs\\handoff';

function walk(d, out = []) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p, out);
    else out.push(p);
  }
  return out;
}

const files = walk(H);
console.log('=== 交接包清单');
let total = 0;
for (const f of files) {
  const rel = path.relative(H, f);
  const sz = fs.statSync(f).size;
  total += sz;
  console.log(`  ${rel.padEnd(42)} ${String(sz).padStart(9)} B`);
}
console.log(`  ---- ${files.length} 个文件, 合计 ${(total/1024).toFixed(1)} KB`);

console.log('\n=== 版本清单');
const inv = JSON.parse(fs.readFileSync(path.join(H, 'versions', 'inventory.json'), 'utf8'));
for (const v of inv) {
  if (!v.hasFile) { console.log(`  ${v.name.padEnd(22)} (无文件)`); continue; }
  console.log(`  ${v.name.padEnd(22)} flag0=${String(v.flagZeroLeft).padStart(2)} ` +
              `u3empty=${v.u3Empty ? 'Y' : 'N'} j9m1=${v.j9mOne ? 'Y' : 'N'} ` +
              `opt=${String(v.optCallCount).padStart(3)} trapCache=${v.trapCacheFixed} ` +
              `l6sites=${v.l6CallSites}`);
}

console.log('\n=== 去味复检');
const BANNED = ['obfusc', 'jscrambler', 'deobf', 'crack', 'anti-debug',
                'minif', 'mangle', 'bypass', 'poison', 'flatten'];
let hits = [];
for (const f of files) {
  if (!/\.(md|json)$/i.test(f)) continue;
  const t = fs.readFileSync(f, 'utf8').toLowerCase();
  for (const b of BANNED) if (t.includes(b)) hits.push(`${path.basename(f)}: ${b}`);
}
console.log(hits.length ? '  FAIL -> ' + hits.join(', ') : '  PASS (0 命中)');

// 代码文件也查
console.log('\n=== code/ 里是否含敏感词（注释/字符串）');
let codeHits = [];
for (const f of files) {
  if (!/\.js$/i.test(f) || !f.includes('code')) continue;
  const t = fs.readFileSync(f, 'utf8').toLowerCase();
  for (const b of ['jscrambler', 'obfusc', 'deobf']) {
    if (t.includes(b)) codeHits.push(`${path.basename(f)}: ${b}`);
  }
}
console.log(codeHits.length ? '  含 -> ' + codeHits.join(', ') : '  PASS');
