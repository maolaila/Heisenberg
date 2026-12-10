/**
 * fix_u3b.js: 更保守的 U3 修复 —— 只降低循环上限，不动延迟。
 *
 * 依据：A 基线（只 unflag）= 0 异常，环境完好，仅卡在 U3 的 1e9 次迭代。
 *      而 fix_u3（同时改延迟）会重新破坏环境 -> 说明动 L$(U3,z_) 有害。
 *
 * 这里只做一件事：j9M = 1e9  ->  j9M = 1
 * 即循环只跑 1 轮，然后 setInterval(U3, 0) 仍按原样注册。
 *
 * 用法: node fix_u3b.js <in> <out> [上限值]
 */
const fs = require('fs');
const parser = require('@babel/parser');

const [inp, outp, lim] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node fix_u3b.js <in> <out> [limit]'); process.exit(2); }
const limit = lim || '1';

let s = fs.readFileSync(inp, 'utf8');
const c = (s.match(/j9M\s*=\s*1e9/g) || []).length;
s = s.replace(/j9M\s*=\s*1e9/g, `j9M = ${limit}`);

try {
  parser.parse(s, { sourceType: 'script', allowReturnOutsideFunction: true });
  console.log('语法 OK');
} catch (e) {
  console.log('语法 FAIL: ' + e.message);
  process.exit(1);
}

fs.writeFileSync(outp, s, 'utf8');
console.log(`j9M=1e9 -> ${limit}: ${c} 处`);
console.log(`写出 ${outp}  ${s.length} chars`);
