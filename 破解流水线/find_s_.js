const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

for (const key of ['S_', 'X9']) {
  console.log(`\n=== "${key}" 被赋值的所有形态`);
  let total = 0;
  for (const p of [`L6hQW["${key}"]`, `L6hQW['${key}']`, `L6hQW.${key}`]) {
    const n = src.split(p).length - 1;
    if (n) { console.log(`  ${p}: ${n} 次`); total += n; }
  }
  if (!total) console.log('  无直接字符串形态');

  // 用变量赋值形态
  const re = new RegExp(`L6hQW\\[([A-Za-z_$][\\w$]*)\\]\\s*=\\s*(function|\\w+)`, 'g');
  let m, shown = 0;
  while ((m = re.exec(src)) && shown < 400) {
    shown++;
  }
  console.log(`  L6hQW[变量]= 共 ${shown} 处`);
}

// S_ 相关：找 R1 = v8; R1 += i4;  -> "S_"
console.log('\n=== R1 构造（S_）');
const i = src.indexOf('R1 = v8');
if (i >= 0) console.log('  ' + JSON.stringify(src.slice(Math.max(0,i-200), i+120)));

// 找 L6hQW["S_"] 或 L6hQW[S_] 的读取
console.log('\n=== L6hQW[R1] 出现');
const n = (src.match(/L6hQW\[R1\]/g) || []).length;
console.log(`  ${n} 次`);
