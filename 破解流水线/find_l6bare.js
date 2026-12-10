const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const t = require('@babel/types');

const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');
const ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true });

// 找所有 "L6hQW = " 这个标识符本身的赋值（不是 L6hQW[...]）
console.log('=== L6hQW 作为整体标识符的赋值');
let k = 0;
traverse(ast, {
  AssignmentExpression(p) {
    const L = p.node.left;
    if (t.isIdentifier(L, { name: 'L6hQW' })) {
      k++;
      console.log(`  @${L.loc ? L.loc.start.line : '?'}  L6hQW = ...`);
    }
  },
  VariableDeclarator(p) {
    if (t.isIdentifier(p.node.id, { name: 'L6hQW' })) {
      k++;
      console.log(`  @${p.node.loc ? p.node.loc.start.line : '?'}  var L6hQW`);
    }
  },
});
if (!k) console.log('  (无)');

// 数一下 L6hQW 作为裸标识符（非 MemberExpression object）出现的次数
let bare = 0;
traverse(ast, {
  Identifier(p) {
    if (p.node.name !== 'L6hQW') return;
    const par = p.parent;
    if (t.isMemberExpression(par) && par.object === p.node) return;
    bare++;
  },
});
console.log(`\nL6hQW 作为裸标识符出现 ${bare} 次`);

// 关键：K4N4Qu1(L6hQW[201298]) 是什么
console.log('\n=== K4N4Qu1 的定义');
traverse(ast, {
  AssignmentExpression(p) {
    const L = p.node.left;
    let nm = null;
    if (t.isIdentifier(L)) nm = L.name;
    if (nm !== 'K4N4Qu1') return;
    console.log(`  @${L.loc ? L.loc.start.line : '?'}`);
  },
  FunctionDeclaration(p) {
    if (p.node.id && p.node.id.name === 'K4N4Qu1') {
      console.log(`  @${p.node.loc ? p.node.loc.start.line : '?'} function K4N4Qu1`);
    }
  },
});

// 第一行 L6hQW[201298] 的函数返回什么
console.log('\n=== 第一个 IIFE 的 return 语句');
const re = /return\s+(O2|globalThis|window)\s*;/g;
let m, c = 0;
while ((m = re.exec(src.slice(0, 3000))) && c < 6) {
  console.log(`  return ${m[1]}`);
  c++;
}
