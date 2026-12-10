/**
 * findcmp.js: 找 s9J 的比对逻辑。
 *
 * s9J(目标, 方法名, 参数个数, 期望指纹, 标志)
 * 定义体只做一件事： a_p(m6J[0][0], B9y[0][0], ...)
 * 所以真正的比对在 a_p 里。
 *
 * 目标：找 a_p 的定义，看它怎么比对、怎么触发自毁。
 */
const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

function balanced(str, start) {
  let i = start, depth = 0;
  for (; i < str.length; i++) {
    if (str[i] === '{') depth++;
    else if (str[i] === '}') { depth--; if (depth === 0) return i; }
  }
  return -1;
}

// 1. a_p 的定义
console.log('=== a_p 定义');
const re = /(?:var\s+)?a_p\s*=/g;
let m, k = 0;
while ((m = re.exec(src)) && k < 5) {
  const from = m.index;
  const bstart = src.indexOf('{', from);
  const bend = balanced(src, bstart);
  if (bend > 0) {
    const body = src.slice(from, bend + 1);
    console.log(`\n@${from}  len=${body.length}`);
    console.log(body.slice(0, 2500));
  }
  k++;
}
if (k === 0) console.log('  (未找到 a_p =)');

// 2. a_p 的所有调用点（第一个）
console.log('\n=== a_p( 调用点（前 3 个）');
const re2 = /a_p\s*\(/g;
k = 0;
while ((m = re2.exec(src)) && k < 3) {
  const ctx = src.slice(Math.max(0, m.index - 100), m.index + 260).replace(/\s+/g, ' ');
  console.log(`  @${m.index}: ...${ctx}...`);
  k++;
}
