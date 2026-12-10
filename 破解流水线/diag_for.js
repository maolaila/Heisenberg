/**
 * 看内联后的 for 循环真实形态，找出为什么 flatten 不匹配。
 */
const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;

const src = fs.readFileSync(process.argv[2], 'utf8');
console.log(`输入 ${src.length} chars`);

const ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true });

let shown = 0;
const stats = { forTotal: 0, forWithSwitch: 0, testNotBin: 0, testOp: {}, discMismatch: 0, exitNotNum: 0, casesLt2: 0 };

traverse(ast, {
  ForStatement(p) {
    stats.forTotal++;
    const { test, body } = p.node;
    const stmts = body.body || [body];
    if (stmts.length !== 1 || stmts[0].type !== 'SwitchStatement') return;
    stats.forWithSwitch++;

    if (!test) { stats.testNotBin++; if (shown < 2) { console.log('\n[无 test]'); shown++; } return; }
    if (test.type !== 'BinaryExpression') { stats.testNotBin++; return; }
    stats.testOp[test.operator] = (stats.testOp[test.operator] || 0) + 1;

    if (shown < 3) {
      shown++;
      console.log(`\n=== for+switch 样例 ${shown}`);
      console.log('  test:', generate(test).code);
      console.log('  switch disc:', generate(stmts[0].discriminant).code);
      const cs = stmts[0].cases.slice(0, 3).map(c => c.test ? generate(c.test).code : 'default');
      console.log('  cases:', cs.join(' | '), `(共 ${stmts[0].cases.length})`);
      console.log('  init:', p.node.init ? generate(p.node.init).code : '(none)');
    }
  },
});

console.log('\n=== 统计');
console.log(JSON.stringify(stats, null, 1));
