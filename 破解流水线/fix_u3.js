/**
 * fix_u3.js: 按 claude 的分析修复 U3 那个 fork bomb。
 *
 * 诊断（claude 原文）：
 *   原意: setInterval(U3, 1e9)   -> 1e9 是"延迟(ms)"
 *   实际: S8 = 1e9 作循环上限, 且延迟塌缩成 z_ = 0
 *   => 1e9 次同步迭代，每轮再注册一个 0 延迟定时器（fork bomb）
 *
 * 修复（最小、保意图）：
 *   case 0: S8 = 1e9      ->  S8 = 1        （只跑一轮）
 *   L$(U3, z_)            ->  L$(U3, 1e9)   （1e9 回到延迟位）
 *
 * 为什么用两处一起改：
 *   只改 S8=1 仍会每 tick 重新进入、重新设 S8=1e9；
 *   只改延迟则仍要空转 1e9 次。
 *
 * 用法: node fix_u3.js <in> <out>
 */
const fs = require('fs');
const [inp, outp] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node fix_u3.js <in> <out>'); process.exit(2); }

let s = fs.readFileSync(inp, 'utf8');
const before = s.length;

// 1) 只针对 U3 里那个 S8 = j9M 的链：j9M = 1e9 -> j9M = 1
const c1 = (s.match(/j9M\s*=\s*1e9/g) || []).length;
s = s.replace(/j9M\s*=\s*1e9/g, 'j9M = 1');

// 2) 把 L$(U3, z_) 的延迟换成 1e9（只改 U3 的那一处调用）
const c2 = (s.match(/L\$\(U3,\s*z_\)/g) || []).length;
s = s.replace(/L\$\(U3,\s*z_\)/g, 'L$(U3, 1e9)');

fs.writeFileSync(outp, s, 'utf8');

// 语法自检
const parser = require('@babel/parser');
try {
  parser.parse(s, { sourceType: 'script', allowReturnOutsideFunction: true });
  console.log('语法 OK');
} catch (e) {
  console.log('语法 FAIL: ' + e.message);
  process.exit(1);
}

console.log(`j9M=1e9 -> 1     : ${c1} 处`);
console.log(`L$(U3,z_) -> 1e9 : ${c2} 处`);
console.log(`写出 ${outp}  ${before} -> ${s.length} chars`);
console.log(`复核: 残留 j9M=1e9 ${(s.match(/j9M\s*=\s*1e9/g)||[]).length}, 残留 L$(U3,z_) ${(s.match(/L\$\(U3,\s*z_\)/g)||[]).length}`);
