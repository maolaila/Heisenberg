const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// L6hQW 是隐式全局？找它第一次被赋值的形态
console.log('=== L6hQW 前 3 处出现的完整上下文');
let pos = 0, k = 0;
while ((pos = src.indexOf('L6hQW', pos)) >= 0 && k < 3) {
  const seg = src.slice(Math.max(0, pos - 60), pos + 120);
  console.log(`\n@${pos}: ${JSON.stringify(seg)}`);
  pos += 6; k++;
}

// 是否有 window.L6hQW 或 this.L6hQW
for (const p of ['window.L6hQW', 'this.L6hQW', 'globalThis.L6hQW', 'L6hQW=']) {
  const n = src.split(p).length - 1;
  console.log(`\n"${p}": ${n} 次`);
}

// 看 file 的最后 —— 是否有 typeof L6hQW 检查
console.log('\n=== 文件末尾 400 字符');
console.log(JSON.stringify(src.slice(-400)));

// 第一个 IIFE 前面有什么
console.log('\n=== 文件开头 200 字符');
console.log(JSON.stringify(src.slice(0, 200)));
