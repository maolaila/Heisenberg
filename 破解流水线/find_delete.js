const fs = require('fs');
const path = require('path');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;

const p = process.argv[2];
const src = fs.readFileSync(p, 'utf8');
console.log(`文件 ${src.length} chars`);

const ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true });

// 1. delete 表达式
const dels = [];
traverse(ast, {
  UnaryExpression(q) {
    if (q.node.operator !== 'delete') return;
    let s = '';
    try { s = require('@babel/generator').default(q.node.argument, {compact:true}).code; } catch(e){}
    dels.push({ arg: s, line: q.node.loc ? q.node.loc.start.line : 0 });
  },
});
console.log(`\n=== delete 表达式 ${dels.length} 个`);
const counts = new Map();
for (const d of dels) counts.set(d.arg, (counts.get(d.arg)||0)+1);
const sorted = [...counts.entries()].sort((a,b)=>b[1]-a[1]);
for (const [k,v] of sorted.slice(0, 30)) console.log(`  ${v}x  delete ${k}`);

// 2. 赋值 undefined 的模式 xxx = void 0 / undefined
let cnt = 0;
traverse(ast, {
  AssignmentExpression(q) {
    const r = q.node.right;
    const isUndef = (r.type === 'UnaryExpression' && r.operator === 'void')
      || (r.type === 'Identifier' && r.name === 'undefined');
    if (!isUndef) return;
    cnt++;
  },
});
console.log(`\n=== 赋值 undefined/void 0 共 ${cnt} 处`);

// 3. 形如 X[Y] = undefined 的（典型自毁）
const selfDestroy = [];
traverse(ast, {
  AssignmentExpression(q) {
    const L = q.node.left, R = q.node.right;
    if (L.type !== 'MemberExpression') return;
    const isUndef = (R.type === 'UnaryExpression' && R.operator === 'void')
      || (R.type === 'Identifier' && R.name === 'undefined');
    if (!isUndef) return;
    let s = '';
    try { s = require('@babel/generator').default(L, {compact:true}).code; } catch(e){}
    selfDestroy.push(s);
  },
});
console.log(`\n=== 成员赋 undefined ${selfDestroy.length} 处（前 20）`);
selfDestroy.slice(0,20).forEach(s=>console.log('  ' + s));

// 4. 直接看文本里 delete 关键字的上下文
console.log('\n=== 文本中 delete 出现次数:', (src.match(/\bdelete\b/g)||[]).length);
let pos = 0, k = 0;
while ((pos = src.search(/\bdelete\b/g)) >= 0 && k < 3) {
  // 只在第一次循环有效，手动推进
  break;
}
const re = /\bdelete\b/g;
let m;
k = 0;
while ((m = re.exec(src)) && k < 6) {
  console.log(`  ...${JSON.stringify(src.slice(Math.max(0,m.index-90), m.index+90))}...`);
  k++;
}
