/**
 * 变体生成：验证 "代码形态" 对运行的影响。
 *   retain : 保留原始行号（最接近原版布局）
 *   notab  : 不换行，单行输出
 * Usage: node rt3.js <in> <out> <mode>
 */
const fs = require('fs');
const parser = require('@babel/parser');
const generate = require('@babel/generator').default;

const [inp, outp, mode] = process.argv.slice(2);
const raw = fs.readFileSync(inp, 'utf8');
const ast = parser.parse(raw, {
  sourceType: 'script',
  allowReturnOutsideFunction: true,
  plugins: ['optionalChaining', 'nullishCoalescingOperator'],
});

const opts = { comments: false, jsescOption: { minimal: true } };
if (mode === 'retain') { opts.retainLines = true; opts.compact = false; }
else if (mode === 'notab') { opts.compact = true; opts.retainLines = true; }

const out = generate(ast, opts).code;
parser.parse(out, { sourceType: 'script', allowReturnOutsideFunction: true });
fs.writeFileSync(outp, out, 'utf8');
console.log(`${mode}: ${raw.length} -> ${out.length} lines=${out.split('\n').length}`);
