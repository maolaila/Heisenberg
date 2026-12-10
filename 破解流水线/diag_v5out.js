const fs = require('fs');
const W = process.env.W || 'D:\\gh-deliver\\0495_v5';
const p = W + '\\files\\bkex\\assets\\main\\index.83574.js';
const src = fs.readFileSync(p, 'utf8');
const lines = src.split('\n');
console.log(`文件 ${src.length} chars, ${lines.length} 行`);
console.log('\n=== 50-80 行');
for (let i = 49; i < 80 && i < lines.length; i++) {
  console.log(`  ${String(i+1).padStart(4)}: ${lines[i].slice(0, 200)}`);
}
console.log('\n=== c3[7] 出现次数:', (src.match(/c3\[7\]/g)||[]).length);
console.log('=== c3[2] 出现次数:', (src.match(/c3\[2\]/g)||[]).length);
const i = src.indexOf('c3[7]');
console.log('\n=== 首次 c3[7] 上下文');
console.log(JSON.stringify(src.slice(Math.max(0,i-400), i+250)));
