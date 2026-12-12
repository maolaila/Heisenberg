/**
 * fix_u3e.js: 按 claude 推荐（选项 E），把 U3 变成真正的 no-op。
 *
 * claude 的依据：
 *   1. U3 只做两件事：把计数器推到 1e9，且每轮注册一个 setInterval(U3, 0)。
 *      无返回值、无状态写入、无输出 -> 纯自保陷阱，不承载任何业务。
 *   2. A（等 42 分钟）不行：每轮排队一个定时器，循环结束时约 1e9 个待执行，
 *      每个又重入 U3 -> 几何级数 -> OOM。
 *   3. B/C/D/E 都会到同一状态（L6hQW.L6() 空对象），U3 只是遮住了它。
 *   => 选最干净的消除法：空函数体，不留下任何活的定时器句柄。
 *
 * 做法：定位 U3 的完整函数体，整体替换成 {}
 *
 * 用法: node fix_u3e.js <in> <out>
 */
const fs = require('fs');
const parser = require('@babel/parser');
const generate = require('@babel/generator').default;
const traverse = require('@babel/traverse').default;
const t = require('@babel/types');

const [inp, outp] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node fix_u3e.js <in> <out>'); process.exit(2); }

const src = fs.readFileSync(inp, 'utf8');
console.log(`输入 ${inp}  ${src.length} chars`);

const ast = parser.parse(src, {
  sourceType: 'script',
  allowReturnOutsideFunction: true,
  plugins: ['optionalChaining', 'nullishCoalescingOperator'],
});

// 找所有名为 U3 的函数（FunctionDeclaration / FunctionExpression）
const targets = [];
traverse(ast, {
  FunctionDeclaration(p) {
    if (p.node.id && p.node.id.name === 'U3') targets.push(p);
  },
  FunctionExpression(p) {
    if (p.node.id && p.node.id.name === 'U3') targets.push(p);
  },
  VariableDeclarator(p) {
    if (t.isIdentifier(p.node.id, { name: 'U3' })
        && (t.isFunctionExpression(p.node.init) || t.isArrowFunctionExpression(p.node.init))) {
      targets.push(p.get('init'));
    }
  },
});

console.log(`找到 ${targets.length} 个名为 U3 的函数`);

let changed = 0;
for (const p of targets) {
  const body = p.node.body;
  if (!t.isBlockStatement(body)) continue;

  // 只处理"含 L$(U3 或 setInterval 自注册"的那个，避免误伤同名函数
  const oldCode = generate(body, { compact: true }).code;
  const looksLikeTrap = oldCode.includes('L$(U3') || oldCode.includes('setInterval');
  console.log(`  @L${p.node.loc ? p.node.loc.start.line : '?'} ` +
              `stmts=${body.body.length} 自注册=${looksLikeTrap} len=${oldCode.length}`);
  if (!looksLikeTrap) {
    console.log('    跳过（不像那个陷阱）');
    continue;
  }

  // 保留原函数签名，只清空函数体
  p.node.body = t.blockStatement([]);
  changed++;
  console.log(`    -> 已清空函数体`);
}

if (!changed) {
  console.log('!! 没有替换任何函数，检查匹配条件');
  process.exit(1);
}

const out = generate(ast, {
  comments: false, compact: false, jsescOption: { minimal: true },
}).code;

parser.parse(out, { sourceType: 'script', allowReturnOutsideFunction: true });
fs.writeFileSync(outp, out, 'utf8');

console.log(`\n已改 ${changed} 处`);
console.log(`写出 ${outp}  ${src.length} -> ${out.length} chars  语法 OK`);

// 复核
const still = (out.match(/L\$\(U3/g) || []).length;
console.log(`残留 L$(U3 : ${still} 处`);
