const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// 找 L6hQW[S_] 的赋值（变量形式）
// S_ 是 R1 = v8 + i4 = "S" + "_" = "S_"
// 所以赋值形式可能是 L6hQW[S_] = ... 或 L6hQW["S_"] = ...

console.log('=== 找 "S_" 作为字符串或标识符');
for (const pat of ['"S_"', "'S_'", 'S_']) {
  const n = src.split(pat).length - 1;
  console.log(`  ${pat}: ${n} 次`);
}

// 列出所有 L6hQW[xxx] = function 的 xxx（含变量名），找哪个变量最终是 S_
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const t = require('@babel/types');
const ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true });

// 建立 "变量 -> 字符串值" 的简单映射
const env = new Map();
const sets = [];
traverse(ast, {
  AssignmentExpression(p) {
    const L = p.node.left;
    if (t.isIdentifier(L)) {
      const r = p.node.right;
      if (t.isStringLiteral(r)) { env.set(L.name, r.value); return; }
      if (t.isBinaryExpression(r) && r.operator === '+') {
        const l = t.isIdentifier(r.left) ? env.get(r.left.name) : (t.isStringLiteral(r.left) ? r.left.value : null);
        const rr = t.isIdentifier(r.right) ? env.get(r.right.name) : (t.isStringLiteral(r.right) ? r.right.value : null);
        if (l != null && rr != null) env.set(L.name, l + rr);
      }
    }
  },
});

console.log('\n=== 值为 "S_" 的变量');
for (const [k, v] of env) {
  if (v === 'S_') console.log(`  ${k} = "S_"`);
}
console.log('\n=== 值为 "X9" 的变量');
for (const [k, v] of env) {
  if (v === 'X9') console.log(`  ${k} = "X9"`);
}
