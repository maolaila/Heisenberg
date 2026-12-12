const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';
const s = fs.readFileSync(path.join(W, 'out/r50/app/assets/main/index.83574.js'), 'utf8');

const col = 1776;
console.log('=== 第 1776 列附近');
console.log(JSON.stringify(s.slice(Math.max(0, col - 500), col + 400)));

console.log('\n=== 前 50 字符（bridge 序言）');
console.log(JSON.stringify(s.slice(0, 300)));

// reduce 用到的地方
console.log('\n=== "reduce" 出现（前 10）');
let i = 0, n = 0;
while ((i = s.indexOf('reduce', i)) >= 0 && n < 10) {
  console.log(`  @${i}: ${JSON.stringify(s.slice(Math.max(0, i - 80), i + 60))}`);
  i += 6; n++;
}
