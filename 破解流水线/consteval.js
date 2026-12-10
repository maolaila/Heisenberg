/**
 * consteval.js: 静态求值"纯字符串拼接"的变量，然后检查 L6hQW[拼接结果] 是否存在。
 *
 * 支持的形态（只用局部简单赋值）：
 *   X = "lit"; X += "lit"; X = Y; X = X + "lit";
 */
const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;
const t = require('@babel/types');

const P = process.argv[2];
const targetVar = process.argv[3] || 'y6';
const src = fs.readFileSync(P, 'utf8');

const ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true });

// 收集所有简单赋值（按源码顺序）
const assigns = [];
traverse(ast, {
  AssignmentExpression(p) {
    const L = p.node.left;
    if (!t.isIdentifier(L)) return;
    assigns.push({
      name: L.name,
      op: p.node.operator,
      right: p.node.right,
      line: L.loc ? L.loc.start.line : 0,
      node: p.node,
      path: p,
    });
  },
});

// 求值器
function evalNode(n, env, depth = 0) {
  if (depth > 10) return null;
  if (t.isStringLiteral(n)) return n.value;
  if (t.isNumericLiteral(n)) return String(n.value);
  if (t.isIdentifier(n)) return env.has(n.name) ? env.get(n.name) : null;
  if (t.isBinaryExpression(n) && n.operator === '+') {
    const l = evalNode(n.left, env, depth + 1);
    const r = evalNode(n.right, env, depth + 1);
    if (l === null || r === null) return null;
    return l + r;
  }
  return null;
}

// 按顺序跑一遍，只记录字符串
const env = new Map();
const history = [];

for (const a of assigns) {
  const v = evalNode(a.right, env);
  if (a.name === targetVar && v !== null) {
    history.push({ line: a.line, op: a.op, val: v });
  }
  if (v === null) {
    if (a.op === '=') env.delete(a.name);
    continue;
  }
  if (a.op === '=') {
    env.set(a.name, v);
  } else if (a.op === '+=') {
    const prev = env.get(a.name);
    if (prev !== undefined) env.set(a.name, prev + v);
  }
}

console.log(`=== ${targetVar} 的求值过程（只显示能算出字符串的）`);
for (const h of history.slice(0, 12)) {
  console.log(`  L${h.line} ${h.op} ${JSON.stringify(h.val)}`);
}
console.log(`  最终值: ${JSON.stringify(env.get(targetVar))}`);

// 再检查 L6hQW[key] 有没有被赋值
const key = env.get(targetVar);
if (key) {
  console.log(`\n=== 检查 L6hQW[${JSON.stringify(key)}] 是否被赋值`);
  const pats = [
    `L6hQW[${JSON.stringify(key)}]`,
    `L6hQW['${key}']`,
    `L6hQW.${key}`,
  ];
  let total = 0;
  for (const p2 of pats) {
    const n = src.split(p2).length - 1;
    if (n) { console.log(`  "${p2}": ${n} 次`); total += n; }
  }
  if (!total) console.log('  未找到直接赋值形态，尝试找 L6hQW["前缀..."] 形式');

  // 打印所有 L6hQW.xxx = function 的属性名（找相似的）
  const props = new Set();
  traverse(ast, {
    AssignmentExpression(p) {
      const L = p.node.left;
      if (!t.isMemberExpression(L)) return;
      if (!t.isMemberExpression(L.object) && !t.isIdentifier(L.object)) return;
      let nm = null;
      if (t.isIdentifier(L.property)) nm = L.property.name;
      else if (t.isStringLiteral(L.property)) nm = L.property.value;
      if (nm) props.add(nm);
    },
  });
  console.log(`  L6hQW 上被赋值的属性名共 ${props.size} 个，含 '${key}' ? ${props.has(key)}`);

  // 找和 key 长度接近的
  const near = [...props].filter(x => x.length === key.length).slice(0, 20);
  console.log(`  同长度(${key.length})属性名样例: ${JSON.stringify(near)}`);
}
