/**
 * fix_d9g.js: 修第二颗定时炸弹 d9g。
 *
 * 依据（实测）：
 *   原版 3 处 1e9：
 *     j9M@19555  U3 的（已修）
 *     A4t@52912  d9g 的 ← 漏了
 *     O4t@695608 是阈值常量 C3T=1e12,O4t=1e9,t4b=1e6，不是循环上限
 *
 *   d9g 与 U3 同模子：
 *     function d9g(){var i6I,A4t,Y3e,G7y;i6I=8;for(;i6I!==7;){
 *       case 6:G7y++;i6I=1;
 *       case 2:M4B(d9g,V0p);i6I=6;     ← 每轮注册定时器
 *       case 8:A4t=1e9;Y3e=A4t;i6I=0;
 *       case 0:G7y=V0p;i6I=1;
 *       case 1:i6I=G7y<Y3e?2:7;        ← 1e9 次空转
 *     }}
 *
 * U3 的修法是 z_=m$k -> z_=1e9（让 G1 初值等于上限，一次就退出）。
 * 这里对 d9g 用同样手法：V0p -> 1e9（在 d9g 的作用域内）。
 *
 * 注意：V0p 是 d9g 所在闭包的变量，可能在别处复用。
 * 所以只改 d9g 函数体内的 case 0:G7y=V0p 这一处，不动全局。
 *
 * 用法: node fix_d9g.js <in> <out>
 */
const fs = require('fs');
const vm = require('vm');

const [inp, outp] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node fix_d9g.js <in> <out>'); process.exit(2); }

let s = fs.readFileSync(inp, 'utf8');
const before = s.length;

// 精确定位 d9g 的 case 0:G7y=V0p
const NEEDLE = 'case 0:G7y=V0p;i6I=1;break;';
const cnt = s.split(NEEDLE).length - 1;
console.log(`needle "${NEEDLE}" 出现 ${cnt} 次`);

if (cnt !== 1) {
  console.log('!! 不是唯一，列出上下文');
  let i = 0, n = 0;
  while ((i = s.indexOf('case 0:G7y=V0p', i)) >= 0 && n < 5) {
    console.log(`  @${i}: ${JSON.stringify(s.slice(i - 60, i + 60))}`);
    i += 10; n++;
  }
  if (cnt === 0) process.exit(1);
}

// 改：G7y=V0p -> G7y=1e9
s = s.replace(NEEDLE, 'case 0:G7y=1e9;i6I=1;break;');
console.log('已改 d9g 的 case 0: G7y=V0p -> G7y=1e9');

// 语法校验（用 vm，和它的做法一致）
try {
  new vm.Script('(function(){' + s + '\n})');
  console.log('语法 OK');
} catch (e) {
  console.log('语法 FAIL: ' + e.message);
  process.exit(1);
}

fs.writeFileSync(outp, s, 'utf8');
console.log(`写出 ${outp}  ${before} -> ${s.length} chars`);

// 复核：d9g 里还有没有 V0p
const i = s.indexOf('function d9g()');
if (i >= 0) {
  const seg = s.slice(i, i + 300);
  console.log('d9g 现在:', JSON.stringify(seg.slice(0, 260)));
}
