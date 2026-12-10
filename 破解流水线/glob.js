/**
 * glob.js: 验证 L6hQW[201298] 返回的"全局对象"是否正确。
 * 判据：在该 IIFE 之后立即检查 window.Object 等是否仍正常。
 * 做法：用 Debugger 在脚本开始处设断点，逐段检查。
 *
 * 简化版：直接看该 IIFE 结尾的返回值，以及 L6hQW 前几个槽位。
 */
const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// 完整打印第一个 IIFE（到 return 结束）
const idx = src.indexOf('L6hQW[201298]');
let i = src.indexOf('{', idx);
let depth = 0, end = -1;
for (let j = i; j < src.length; j++) {
  if (src[j] === '{') depth++;
  else if (src[j] === '}') { depth--; if (depth === 0) { end = j; break; } }
}
console.log('=== 完整第一个 IIFE');
console.log(src.slice(idx, end + 3));

// 看 L6hQW 的前几个赋值
console.log('\n=== L6hQW 前 5 个槽位赋值');
const re = /L6hQW\[(\d+)\]\s*=/g;
let m, k = 0;
while ((m = re.exec(src)) && k < 8) {
  const after = src.slice(m.index + m[0].length, m.index + m[0].length + 90);
  console.log(`  L6hQW[${m[1]}] = ${after.replace(/\n\s*/g, ' ').slice(0, 80)}`);
  k++;
}
