/**
 * 静态诊断：找出"同一槽位被赋多个不同值"的池，这是内联最经典的错误源。
 * 也统计动态索引、以及被当作函数/对象使用的槽位。
 */
const fs = require('fs');
const path = require('path');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;

const src = fs.readFileSync(process.argv[2], 'utf8');
console.log(`输入 ${src.length} chars`);

const ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true });
const isArgs = (n) => n && n.type === 'ArrayExpression' && n.elements.length === 1
  && n.elements[0].type === 'Identifier' && n.elements[0].name === 'arguments';

const pools = [];
const byBinding = new Map();

traverse(ast, {
  VariableDeclarator(p) {
    if (p.node.id.type === 'Identifier' && isArgs(p.node.init)) {
      const b = p.scope.getBinding(p.node.id.name);
      const pool = { name: p.node.id.name, binding: b, assigns: [], reads: 0,
                     dynReads: 0, callUse: 0, memberUse: 0, loc: p.node.loc };
      pools.push(pool);
      if (b) byBinding.set(b, pool);
    }
  },
});

console.log(`池 ${pools.length} 个`);

const resolve = (p, name) => {
  const b = p.scope.getBinding(name);
  return b && byBinding.has(b) ? byBinding.get(b) : null;
};

traverse(ast, {
  AssignmentExpression(p) {
    const L = p.node.left;
    if (!L || L.type !== 'MemberExpression' || !L.object || L.object.type !== 'Identifier') return;
    const pool = resolve(p, L.object.name);
    if (!pool) return;
    const dyn = !L.property || L.property.type !== 'NumericLiteral';
    let val = '?';
    try { val = generate(p.node.right, { compact: true }).code.slice(0, 40); } catch (e) {}
    pool.assigns.push({ idx: dyn ? 'DYN' : L.property.value, op: p.node.operator, val });
  },
});

// 读用形态
traverse(ast, {
  MemberExpression(p) {
    if (!p.node.object || p.node.object.type !== 'Identifier') return;
    const pool = resolve(p, p.node.object.name);
    if (!pool) return;
    if (!p.node.property || p.node.property.type !== 'NumericLiteral') { pool.dynReads++; return; }
    const par = p.parent;
    if (par.type === 'CallExpression' && par.callee === p.node) { pool.callUse++; return; }
    if (par.type === 'MemberExpression' && par.object === p.node) { pool.memberUse++; return; }
    pool.reads++;
  },
});

let multiTotal = 0;
for (const pool of pools) {
  const byIdx = new Map();
  for (const a of pool.assigns) {
    if (!byIdx.has(a.idx)) byIdx.set(a.idx, []);
    byIdx.get(a.idx).push(a);
  }
  const multi = [];
  for (const [idx, list] of byIdx) {
    const vals = new Set(list.map(x => x.op + ':' + x.val));
    if (vals.size > 1) multi.push({ idx, n: list.length, vals: [...vals].slice(0, 3) });
  }
  multiTotal += multi.length;
  console.log(`\n池 ${pool.name}: 赋值 ${pool.assigns.length}, 读 ${pool.reads}, ` +
    `动态读 ${pool.dynReads}, 调用 ${pool.callUse}, 当对象 ${pool.memberUse}, ` +
    `重复赋值槽 ${multi.length}`);
  for (const m of multi.slice(0, 6)) {
    console.log(`   槽 ${m.idx}: ${m.n} 次  ${JSON.stringify(m.vals)}`);
  }
  if (pool.dynReads > 0 || pool.callUse > 0) {
    console.log(`   !! 有动态读取/被调用，内联必须谨慎`);
  }
}

console.log(`\n=== 重复赋值槽合计 ${multiTotal}`);
