const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;

const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// 目标: 检查 L6hQW 这个池里的槽位 9/40/748/97/58 有没有被赋值成非函数
// 以及 z6 是什么
console.log('=== z6 相关');
let pos = 0, k = 0;
while ((pos = src.indexOf('z6', pos)) >= 0 && k < 12) {
  const ctx = src.slice(Math.max(0, pos - 110), pos + 110).replace(/\s+/g, ' ');
  // 只打印看起来是标识符的
  const before = src[pos-1] || ' ';
  const after = src[pos+2] || ' ';
  if (!/[\w$]/.test(before) && !/[\w$]/.test(after)) {
    console.log(`  @${pos}: ...${ctx}...`);
    k++;
  }
  pos += 2;
}

console.log('\n=== L6hQW 的声明（它是对象还是数组）');
const idx = src.indexOf('L6hQW');
console.log(`  首现 @${idx}: ${JSON.stringify(src.slice(idx, idx + 200))}`);

// L6hQW = {} 或 L6hQW = [] ?
const re = /L6hQW\s*=\s*[\[{]/g;
let m;
while ((m = re.exec(src)) && k < 5) {
  console.log(`  L6hQW = ... @${m.index}: ${JSON.stringify(src.slice(m.index, m.index + 120))}`);
  k++;
}
const re2 = /var\s+L6hQW|L6hQW\s*=\s*window|L6hQW\s*=\s*this/g;
k = 0;
while ((m = re2.exec(src)) && k < 8) {
  console.log(`  decl @${m.index}: ${JSON.stringify(src.slice(m.index, m.index + 100))}`);
  k++;
}
