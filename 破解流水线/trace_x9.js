/**
 * bp_get.js: 在 L6hQW.L6() 里下断点，看 [40] 的值怎么产生。
 *
 * 做法：用 Debugger.setBreakpointByUrl 在 L6 函数处断点，
 * 然后 evaluateOnCallFrame 读 G / W。
 * 但 L6 的 body 是 `var G=L6hQW[522635], W=G.H6p7AnO; return ...`
 * 所以 [40] 来自 W[40]，W = G.H6p7AnO = x6（new (L6hQW["X9"]())({},h1) 的实例）
 *
 * 关键：x6 的 [40] 来自 h1.get 的返回，即 L6hQW["X9"] 的构造函数里填的。
 */
const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// X9 的构造函数在哪
console.log('=== 找 "X9" 相关的函数定义');
// X9 = "X" + "9"，赋值形态：L6hQW[X9] = function 或 L6hQW["X9"] = function
// 先找所有 L6hQW[变量] = function，再用上下文猜

// 找 h1 的 get 函数（就是那个 trap）
const i = src.indexOf('h1[j8] = function');
if (i >= 0) {
  console.log(`\n=== h1[j8] get trap @${i}`);
  let b = src.indexOf('{', i), d = 0, e = -1;
  for (let j = b; j < src.length; j++) {
    if (src[j] === '{') d++;
    else if (src[j] === '}') { d--; if (d === 0) { e = j; break; } }
  }
  console.log(src.slice(i, e + 1));
}

// x6 的构造：new (L6hQW[z6]())({}, h1)
const j = src.indexOf('new (L6hQW[z6]())');
if (j >= 0) {
  console.log(`\n=== x6 构造 @${j}`);
  console.log('  ' + JSON.stringify(src.slice(Math.max(0, j - 120), j + 120)));
}

// 那么 L6hQW["X9"] 是一个构造函数，它接收 (target, h1) 并把 h1.get 挂到 target
// 找所有 function 接收两个参数且用到 .get 的
console.log('\n=== 找含 "arguments" 且可能构造对象的 IIFE（前 5 个 L6hQW[数字]=function）');
const re = /L6hQW\[(\d+)\]\s*=\s*function/g;
let m, k = 0;
while ((m = re.exec(src)) && k < 8) {
  const pos = m.index;
  console.log(`  L6hQW[${m[1]}] @${pos}  (L${src.slice(0,pos).split('\n').length})`);
  k++;
}
