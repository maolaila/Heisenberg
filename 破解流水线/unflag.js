/**
 * unflag.js: 把 s9J(...) 的最后一个参数从 0 改成 1。
 *
 * 依据（实测）：
 *   a_p 的状态机里
 *     case 89: n3T = g9u[0][5] !== 0 ? 75 : 10;
 *   第 6 个实参（= s9J 的第 5 个）= 0 时走 case 10（安装替身/劫持）
 *                                    非 0 时走 case 75（只记录）
 *   因此把 0 改成 1 就关闭劫持，保留检测逻辑。
 *
 * 只改 s9J 调用，不碰其他任何 0。
 *
 * 用法: node unflag.js <in> <out>
 */
const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;
const t = require('@babel/types');

const [inp, outp] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node unflag.js <in> <out>'); process.exit(2); }

const src = fs.readFileSync(inp, 'utf8');
console.log(`输入 ${inp}  ${src.length} chars`);

const ast = parser.parse(src, {
  sourceType: 'script',
  allowReturnOutsideFunction: true,
  plugins: ['optionalChaining', 'nullishCoalescingOperator'],
});

// 先确认 s9J 是本文件里的函数
let s9jCount = 0;
traverse(ast, {
  CallExpression(p) {
    if (t.isIdentifier(p.node.callee, { name: 's9J' })) s9jCount++;
  },
});
console.log(`s9J 调用点 ${s9jCount} 个`);

let changed = 0;
const details = [];
traverse(ast, {
  CallExpression(p) {
    if (!t.isIdentifier(p.node.callee, { name: 's9J' })) return;
    const args = p.node.arguments;
    if (args.length < 5) return;
    const last = args[args.length - 1];
    if (!t.isNumericLiteral(last) || last.value !== 0) return;

    // 记录一下（前 5 条的描述，便于核对）
    if (details.length < 5) {
      const src2 = generate(p.node, { compact: true }).code;
      details.push(src2.slice(0, 110));
    }
    last.value = 1;
    if (last.extra) delete last.extra;
    changed++;
  },
});

const out = generate(ast, {
  comments: false, compact: false, jsescOption: { minimal: true },
}).code;

// 语法校验
parser.parse(out, { sourceType: 'script', allowReturnOutsideFunction: true });
fs.writeFileSync(outp, out, 'utf8');

console.log(`已改 ${changed} 处  0 -> 1`);
details.forEach(d => console.log('  例: ' + d));
console.log(`输出 ${outp}  ${out.length} chars  语法 OK`);

// 复核：还有没有残留的 s9J(...,0)
const re = /s9J\s*\([^;]{0,200}?,\s*0\s*\)/g;
const rest = (out.match(re) || []).length;
console.log(`残留 s9J(...,0): ${rest} 处`);
