/**
 * findkey.js: 找 L6hQW[变量] = ... 的赋值，并把变量求值成字符串。
 */
const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const t = require('@babel/types');

const P = process.argv[2];
const wantKey = process.argv[3] || 's1';
const src = fs.readFileSync(P, 'utf8');

const ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true });

// 1. 收集所有简单字符串赋值（按顺序）
const assigns = [];
traverse(ast, {
  AssignmentExpression(p) {
    const L = p.node.left;
    if (!t.isIdentifier(L)) return;
    assigns.push({ name: L.name, op: p.node.operator, right: p.node.right,
                   line: L.loc ? L.loc.start.line : 0 });
  },
});

function evalNode(n, env, depth = 0) {
  if (depth > 10) return null;
  if (t.isStringLiteral(n)) return n.value;
  if (t.isNumericLiteral(n)) return String(n.value);
  if (t.isIdentifier(n)) return env.has(n.name) ? env.get(n.name) : null;
  if (t.isBinaryExpression(n) && n.operator === '+') {
    const l = evalNode(n.left, env, depth+1);
    const r = evalNode(n.right, env, depth+1);
    return (l === null || r === null) ? null : l + r;
  }
  return null;
}

// 2. 按顺序求值，记录每次 L6hQW[key] 赋值的当时环境
const env = new Map();
const l6sets = [];

// 一次遍历，同时处理两类节点，用位置排序
const events = [];

traverse(ast, {
  AssignmentExpression(p) {
    const L = p.node.left;
    const pos = p.node.start;
    if (t.isIdentifier(L)) {
      events.push({ pos, kind: 'var', node: p.node });
    } else if (t.isMemberExpression(L)
               && t.isIdentifier(L.object, { name: 'L6hQW' })
               && !t.isNumericLiteral(L.property)) {
      events.push({ pos, kind: 'l6', node: p.node });
    }
  },
});

events.sort((a, b) => a.pos - b.pos);

let hitCount = 0;
for (const e of events) {
  if (e.kind === 'var') {
    const n = e.node;
    const v = evalNode(n.right, env);
    if (v === null) continue;
    if (n.operator === '=') env.set(n.left.name, v);
    else if (n.operator === '+=') {
      const prev = env.get(n.left.name);
      if (prev !== undefined) env.set(n.left.name, prev + v);
    }
  } else {
    const n = e.node;
    const key = evalNode(n.left.property, env);
    if (key === wantKey) {
      hitCount++;
      const r = n.right;
      let desc = '';
      try {
        desc = r.type === 'FunctionExpression' || r.type === 'ArrowFunctionExpression'
          ? 'function' : r.type;
      } catch (x) {}
      console.log(`  L${n.loc ? n.loc.start.line : '?'} L6hQW[${JSON.stringify(key)}] = ${desc}`);
    }
  }
}

console.log(`\nL6hQW[${JSON.stringify(wantKey)}] 赋值 ${hitCount} 处`);

// 若没找到，打印所有非数字键的 L6 赋值（前 30）
if (!hitCount) {
  console.log('\n=== 所有 L6hQW[非数字] 赋值（前 30）');
  const env2 = new Map();
  let shown = 0;
  for (const e of events) {
    if (e.kind === 'var') {
      const n = e.node;
      const v = evalNode(n.right, env2);
      if (v === null) continue;
      if (n.operator === '=') env2.set(n.left.name, v);
      else if (n.operator === '+=') {
        const prev = env2.get(n.left.name);
        if (prev !== undefined) env2.set(n.left.name, prev + v);
      }
    } else if (shown < 30) {
      const n = e.node;
      const key = evalNode(n.left.property, env2);
      const keyDesc = key === null ? `(变量:${n.left.property.name || n.left.property.type})` : JSON.stringify(key);
      console.log(`  L${n.loc ? n.loc.start.line : '?'} L6hQW[${keyDesc}] = ${n.right.type}`);
      shown++;
    }
  }
}
