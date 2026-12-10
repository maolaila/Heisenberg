const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');
const lines = src.split('\n');
const ln = parseInt(process.argv[3] || '680', 10);

console.log(`=== 第 ${ln} 行附近（处理后）`);
for (let i = ln - 8; i < ln + 6 && i < lines.length; i++) {
  const mark = (i === ln - 1) ? '>>' : '  ';
  console.log(`${mark}${String(i+1).padStart(5)}: ${lines[i].slice(0, 220)}`);
}

// y6 是什么
console.log('\n=== y6 的赋值');
const re = /\by6\s*=\s*([^;]{1,60});/g;
let m, k = 0;
while ((m = re.exec(src)) && k < 8) {
  const ctx = src.slice(Math.max(0, m.index - 80), m.index + 90).replace(/\s+/g, ' ');
  console.log(`  ${m[0].slice(0, 50)}   ctx: ...${ctx}...`);
  k++;
}
if (!k) console.log('  (无 y6=)');

// L6hQW[y6] 的所有出现
console.log('\n=== L6hQW[y6] 出现');
console.log(`  次数: ${(src.match(/L6hQW\[y6\]/g) || []).length}`);
