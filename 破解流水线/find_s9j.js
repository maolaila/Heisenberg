const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;

const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// 1. s9J 的定义
console.log('=== s9J 定义');
let pos = 0, k = 0;
while ((pos = src.indexOf('s9J', pos)) >= 0 && k < 8) {
  const ctx = src.slice(Math.max(0, pos - 60), pos + 420).replace(/\s+/g, ' ');
  if (ctx.includes('s9J =') || ctx.includes('s9J=') || ctx.includes('function s9J')) {
    console.log(`  @${pos}: ${ctx.slice(0, 480)}`);
  }
  pos += 3; k++;
}

// 2. s9J 调用点的完整列表
console.log('\n=== 所有 s9J( 调用（截取前 40 个参数组合）');
const re = /s9J\s*\(/g;
let m; k = 0;
const calls = [];
while ((m = re.exec(src)) && k < 60) {
  // 从 ( 开始配平括号
  let i = m.index + 4;
  let depth = 0, start = i;
  for (; i < src.length; i++) {
    if (src[i] === '(') depth++;
    else if (src[i] === ')') { depth--; if (depth === 0) { break; } }
  }
  calls.push(src.slice(m.index, i + 1).replace(/\s+/g, ' '));
  k++;
}
console.log(`  共 ${calls.length} 处`);
for (const c of calls.slice(0, 30)) console.log('  ' + c.slice(0, 130));

// 3. 出错行附近（s9J 之后做了什么）
console.log('\n=== s9J 调用块之后 30 行');
const lines = src.split('\n');
const firstS9J = src.indexOf('s9J(');
if (firstS9J > 0) {
  const lineNo = src.slice(0, firstS9J).split('\n').length;
  for (let i = lineNo - 3; i < lineNo + 12 && i < lines.length; i++) {
    console.log(`  ${String(i+1).padStart(5)}: ${lines[i].slice(0, 200)}`);
  }
}
