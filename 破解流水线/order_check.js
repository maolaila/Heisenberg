/**
 * order_check.js: 检查 L6hQW["S_"] 的赋值位置 vs 第 5196 行的读取位置。
 * 直接测假设 (b)：是不是前向引用。
 */
const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');
const lines = src.split('\n');
const readLine = parseInt(process.argv[3] || '5196', 10);

// 1. 读取点在哪
const readPos = src.split('\n').slice(0, readLine).join('\n').length;
console.log(`读取点（L${readLine}）字符位置 ≈ ${readPos}`);
console.log(`  该行: ${lines[readLine-1].slice(0, 150)}`);

// 2. 找所有 "S_" 相关的位置
// S_ 是 R1 = "S" + "_" 构造的，所以找 L6hQW[R1] 的赋值/读取
// 但更直接：找所有 L6hQW[xxx] = function 的位置，看有没有在 readPos 之前的

// 先找 R1 = v8; R1 += i4 这种构造（v8="S", i4="_"）
console.log('\n=== 找 "S" + "_" 的构造点');
const re1 = /(\w+)\s*=\s*["']S["']\s*;[\s\S]{0,200}?\1\s*\+=\s*["']_["']/g;
let m, k = 0;
while ((m = re1.exec(src)) && k < 5) {
  const pos = m.index;
  console.log(`  @${pos} (L${src.slice(0,pos).split('\n').length}) var=${m[1]}`);
  k++;
}

// 3. 关键：找 L6hQW["S_"] 或 L6hQW[S_] 的 **赋值**（不是读取）
// 赋值形态: L6hQW[X] = function / L6hQW.X = function
// 我们要找 key 最终解析成 "S_" 的
console.log('\n=== 所有 L6hQW[xxx] = 的位置（按源码顺序，前 40 个非数字键）');
const re2 = /L6hQW\s*\[\s*([A-Za-z_$][\w$]*)\s*\]\s*=\s*(function|\{)/g;
let n = 0;
while ((m = re2.exec(src)) && n < 40) {
  const pos = m.index;
  const ln = src.slice(0, pos).split('\n').length;
  const afterRead = pos > readPos ? '  <<< 在读取点之后' : '';
  console.log(`  L${String(ln).padStart(5)}  L6hQW[${m[1]}] = ${m[2]}${afterRead}`);
  n++;
}

// 4. 用简单环境求值：哪个变量名 == "S_"
console.log('\n=== 静态求值：值为 "S_" 的变量名');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const t = require('@babel/types');
const ast = parser.parse(src, { sourceType: 'script', allowReturnOutsideFunction: true });

const env = new Map();
traverse(ast, {
  AssignmentExpression(p) {
    const L = p.node.left, R = p.node.right;
    if (!t.isIdentifier(L)) return;
    if (t.isStringLiteral(R)) { env.set(L.name, R.value); return; }
    if (t.isBinaryExpression(R) && R.operator === '+') {
      const l = t.isIdentifier(R.left) ? env.get(R.left.name)
              : (t.isStringLiteral(R.left) ? R.left.value : null);
      const r = t.isIdentifier(R.right) ? env.get(R.right.name)
              : (t.isStringLiteral(R.right) ? R.right.value : null);
      if (l != null && r != null) {
        const prev = env.get(L.name);
        if (p.node.operator === '+=') {
          if (prev != null) env.set(L.name, prev + l + r);
        } else {
          env.set(L.name, l + r);
        }
      }
    }
  },
});
const sVars = [];
for (const [k2, v] of env) if (v === 'S_') sVars.push(k2);
console.log(`  变量: ${JSON.stringify(sVars)}`);

// 5. 这些变量作为键的 L6hQW[...] 赋值在哪
for (const v of sVars) {
  const re3 = new RegExp(`L6hQW\\s*\\[\\s*${v}\\s*\\]\\s*=`, 'g');
  let mm, c = 0;
  while ((mm = re3.exec(src)) && c < 5) {
    const pos = mm.index;
    const ln = src.slice(0, pos).split('\n').length;
    const flag = pos > readPos ? '  <<< 读取点之后' : '';
    console.log(`  L${String(ln).padStart(5)}  L6hQW[${v}] = ...${flag}`);
    c++;
  }
  if (!c) console.log(`  L6hQW[${v}] 无直接赋值`);
}

// 6. 也检查 X9
const x9Vars = [];
for (const [k2, v] of env) if (v === 'X9') x9Vars.push(k2);
console.log(`\n=== 值为 "X9" 的变量: ${JSON.stringify(x9Vars)}`);
for (const v of x9Vars) {
  const re4 = new RegExp(`L6hQW\\s*\\[\\s*${v}\\s*\\]\\s*=`, 'g');
  let mm, c = 0;
  while ((mm = re4.exec(src)) && c < 5) {
    const pos = mm.index;
    const ln = src.slice(0, pos).split('\n').length;
    const flag = pos > readPos ? '  <<< 读取点之后' : '';
    console.log(`  L${String(ln).padStart(5)}  L6hQW[${v}] = ...${flag}`);
    c++;
  }
  if (!c) console.log(`  L6hQW[${v}] 无直接赋值`);
}
