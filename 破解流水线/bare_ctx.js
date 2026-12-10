const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;
const t = require('@babel/types');

const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');
const ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true });

console.log('=== L6hQW 作为裸标识符的 7 处上下文');
let k = 0;
traverse(ast, {
  Identifier(p) {
    if (p.node.name !== 'L6hQW') return;
    const par = p.parent;
    if (t.isMemberExpression(par) && par.object === p.node) return;
    k++;
    // 找所在语句
    let q = p;
    while (q.parentPath && !q.parentPath.isStatement()) q = q.parentPath;
    let code = '';
    try { code = generate(q.node, { compact: true }).code.slice(0, 200); } catch (e) {}
    console.log(`\n  #${k} @L${p.node.loc ? p.node.loc.start.line : '?'}`);
    console.log(`     父: ${par.type}`);
    console.log(`     语句: ${JSON.stringify(code)}`);
  },
});

console.log(`\n共 ${k} 处`);
