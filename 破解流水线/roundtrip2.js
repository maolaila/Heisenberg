/**
 * roundtrip 变体：验证 "体积/格式" 是否为故障因。
 *   rt_pretty   : 默认美化（已知 HUNG）
 *   rt_compact  : compact 输出
 *   rt_tabs     : tab 缩进美化
 * 用法: node roundtrip2.js <in> <out> <mode>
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
if (mode === 'compact') opts.compact = true;
else if (mode === 'tabs') { opts.compact = false; opts.jsescOption = { minimal: true }; }

const out = generate(ast, opts).code;
parser.parse(out, { sourceType: 'script', allowReturnOutsideFunction: true });
fs.writeFileSync(outp, out, 'utf8');
console.log(`${mode}: ${raw.length} -> ${out.length} 语法OK`);
