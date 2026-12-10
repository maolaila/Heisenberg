const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;

const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');
console.log(`文件 ${src.length} chars`);

// 找所有对 prototype 相关属性的写入
const ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true });

console.log('\n=== 所有 X.prototype.Y = 形式的赋值');
const protWrites = [];
traverse(ast, {
  AssignmentExpression(p) {
    const L = p.node.left;
    if (L.type !== 'MemberExpression') return;
    if (L.object.type !== 'MemberExpression') return;
    const objOfObj = L.object.object;
    let protName = null;
    if (L.object.property.type === 'Identifier') protName = L.object.property.name;
    else if (L.object.property.type === 'StringLiteral') protName = L.object.property.value;
    if (protName !== 'prototype') return;
    let s = '';
    try { s = generate(p.node, { compact: true }).code; } catch (e) {}
    let o = '';
    try { o = generate(objOfObj, { compact: true }).code; } catch (e) {}
    protWrites.push({ obj: o, code: s.slice(0, 160), line: L.loc ? L.loc.start.line : 0 });
  },
});

const byObj = new Map();
for (const w of protWrites) {
  if (!byObj.has(w.obj)) byObj.set(w.obj, []);
  byObj.get(w.obj).push(w);
}
console.log(`  共 ${protWrites.length} 处，涉及 ${byObj.size} 个对象`);
for (const [o, ws] of [...byObj.entries()].slice(0, 15)) {
  console.log(`\n  --- ${o}  (${ws.length} 处)`);
  for (const w of ws.slice(0, 6)) {
    console.log(`      L${w.line}: ${w.code}`);
  }
}

// 特别关注 push
console.log('\n=== 文本中含 "push" 的赋值');
const re = /([A-Za-z_$][\w$]*(?:\[[^\]]+\])*(?:\.[A-Za-z_$][\w$]*|\[[^\]]+\]))*\s*=\s*[^;]{0,60}push[^;]{0,40}/g;
let m, k = 0;
while ((m = re.exec(src)) && k < 10) {
  console.log(`  ${JSON.stringify(m[0].slice(0,150))}`);
  k++;
}
console.log(`  (push 全文出现 ${(src.match(/push/g)||[]).length} 次)`);
