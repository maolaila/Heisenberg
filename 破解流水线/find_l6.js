const fs = require('fs');
const path = require('path');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;

const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');
console.log(`文件 ${src.length} chars`);

// 1. 出错行附近
const lines = src.split('\n');
const errLine = parseInt(process.argv[3] || '4586', 10);
console.log(`\n=== 第 ${errLine} 行附近`);
for (let i = errLine - 6; i < errLine + 4 && i < lines.length; i++) {
  const mark = (i === errLine - 1) ? '>>' : '  ';
  console.log(`${mark}${String(i+1).padStart(5)}: ${lines[i].slice(0, 240)}`);
}

// 2. L6 的定义
const ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true });

console.log('\n=== L6 相关赋值');
traverse(ast, {
  AssignmentExpression(p) {
    const L = p.node.left;
    // L6hQW.L6 = ... 或 L6hQW["L6"] = ...
    let nameL = null;
    if (L.type === 'MemberExpression' && L.property) {
      if (L.property.type === 'Identifier') nameL = L.property.name;
      else if (L.property.type === 'StringLiteral') nameL = L.property.value;
    }
    if (nameL !== 'L6') return;
    let code = '';
    try { code = generate(p.node.right, { compact: true }).code; } catch (e) {}
    console.log(`  L6hQW.L6 = ${code.slice(0, 400)}`);
  },
});

console.log('\n=== 文本中 L6 的所有用法');
const re = /L6\s*\(\s*\)/g;
let m, k = 0;
while ((m = re.exec(src)) && k < 20) {
  const ctx = src.slice(Math.max(0, m.index - 70), m.index + 70).replace(/\s+/g, ' ');
  console.log(`  ...${ctx}...`);
  k++;
}
