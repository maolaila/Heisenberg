const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// F6 是什么？claude 说 "they only ever read F6[40]"
console.log('=== F6 相关');
let pos = 0, k = 0;
while ((pos = src.indexOf('F6', pos)) >= 0 && k < 12) {
  const b = src[pos-1] || ' ', a = src[pos+2] || ' ';
  if (!/[\w$]/.test(b) && !/[\w$]/.test(a)) {
    const ctx = src.slice(Math.max(0, pos - 120), pos + 130).replace(/\s+/g, ' ');
    console.log(`\n  F6 @${pos}: ...${ctx}...`);
    k++;
  }
  pos += 2;
}

// p0 / h1 / x6 的定义和用法
console.log('\n\n=== p0 出现次数:', (src.match(/\bp0\b/g) || []).length);
console.log('=== h1 出现次数:', (src.match(/\bh1\b/g) || []).length);
console.log('=== x6 出现次数:', (src.match(/\bx6\b/g) || []).length);

// 看 522635 那个 IIFE 的完整内容
const i = src.indexOf('L6hQW[522635]');
if (i >= 0) {
  let b = src.indexOf('{', i), d = 0, e = -1;
  for (let j = b; j < src.length; j++) {
    if (src[j] === '{') d++;
    else if (src[j] === '}') { d--; if (d === 0) { e = j; break; } }
  }
  console.log(`\n=== L6hQW[522635] IIFE len=${e-i}`);
  console.log(src.slice(i, e + 1));
}
