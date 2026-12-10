const fs = require('fs');
const p = process.argv[2] || 'D:\\gh-deliver\\bis_v7\\files\\bkex\\assets\\main\\index.83574.js';
const lines = fs.readFileSync(p, 'utf8').split('\n');
console.log(`文件 ${lines.length} 行`);
for (const ln of [1296, 1535, 2438, 2500, 2731, 4585]) {
  console.log(`\n===== 第 ${ln} 行`);
  for (let i = Math.max(0, ln-6); i < Math.min(lines.length, ln+3); i++) {
    const mark = (i === ln-1) ? '>>' : '  ';
    console.log(`${mark}${String(i+1).padStart(5)}: ${lines[i].slice(0,220)}`);
  }
}
