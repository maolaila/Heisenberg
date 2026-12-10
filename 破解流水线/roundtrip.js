/**
 * 原样 roundtrip：parse 后立刻 generate，不做任何 AST 改动。
 * 用途：判定 "格式化本身是否破坏代码"。
 * 用法: node roundtrip.js <in> <out>
 */
const fs = require('fs');
const parser = require('@babel/parser');
const generate = require('@babel/generator').default;

const [inp, outp] = process.argv.slice(2);
const raw = fs.readFileSync(inp, 'utf8');
const ast = parser.parse(raw, {
  sourceType: 'script',
  allowReturnOutsideFunction: true,
  plugins: ['optionalChaining', 'nullishCoalescingOperator'],
});
const out = generate(ast, { comments: false, compact: false,
                            jsescOption: { minimal: true } }).code;
parser.parse(out, { sourceType: 'script', allowReturnOutsideFunction: true });
fs.writeFileSync(outp, out, 'utf8');
console.log(`${raw.length} -> ${out.length} 语法OK`);
