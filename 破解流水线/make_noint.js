/**
 * make_noint.js: 从 A 基线生成"去掉 U3 里 setInterval 注册"的变体。
 * 用法: node make_noint.js <in> <out>
 */
const fs = require('fs');
const [inp, outp] = process.argv.slice(2);
let s = fs.readFileSync(inp, 'utf8');

const before = (s.match(/L\$\(U3,\s*z_\)/g) || []).length;
s = s.replace(/L\$\(U3,\s*z_\)/g, 'void 0');
const after = (s.match(/L\$\(U3,\s*z_\)/g) || []).length;

fs.writeFileSync(outp, s, 'utf8');
console.log(`去掉 L$(U3,z_) 注册: ${before} -> ${after}`);
console.log(`写出 ${outp}  ${s.length} chars`);
