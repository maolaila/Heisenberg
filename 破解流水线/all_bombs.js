const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';
const ORIG = path.join(W, 'original', 'app/assets/main/index.83574.js');
const s = fs.readFileSync(ORIG, 'utf8');

console.log('=== 三个 1e9 的完整上下文');
for (const at of [19555, 52912, 695608]) {
  console.log(`\n--- @${at}`);
  console.log(JSON.stringify(s.slice(at - 400, at + 320)));
}

console.log('\n=== 所有 "for(;X!==N;){switch" 的函数名与是否含 1e9');
// 找 function NAME(){ ... for(;X!==N;){switch(X){ ... } } }
const re = /function\s+(\w+)\s*\(\s*\)\s*\{([\s\S]{0,700}?)\}\s*(?=[;,)])/g;
let m;
const rows = [];
while ((m = re.exec(s))) {
  const name = m[1];
  const body = m[2];
  if (!/for\s*\(\s*;\s*\w+\s*!==/.test(body)) continue;
  const has1e9 = body.includes('1e9');
  // 找 setInterval 风格调用 (fn, var)
  const iv = body.match(/\((\w+)\s*,\s*(\w+)\)/g);
  rows.push({ name, at: m.index, len: body.length, has1e9, iv: iv ? iv.join(' ') : '-' });
}
console.log(`共 ${rows.length} 个"零参状态机函数"`);
for (const r of rows) {
  console.log(`  ${r.name.padEnd(6)} @${String(r.at).padStart(7)}  1e9=${r.has1e9 ? 'YES' : 'no '}  ${r.iv}`);
}

console.log('\n=== 结论：含 1e9 的共');
const bombs = rows.filter(r => r.has1e9);
console.log(`  ${bombs.length} 个: ${bombs.map(b => b.name).join(', ')}`);
