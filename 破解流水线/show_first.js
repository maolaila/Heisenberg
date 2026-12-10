const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// 第一个 IIFE：L6hQW[201298]
const idx = src.indexOf('L6hQW[201298]');
console.log(`L6hQW[201298] @${idx}`);
if (idx >= 0) {
  console.log('\n=== 前 1800 字符');
  console.log(src.slice(idx, idx + 1800));
}
