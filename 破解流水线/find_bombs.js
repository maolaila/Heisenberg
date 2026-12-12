const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';
const ORIG = path.join(W, 'original', 'app/assets/main/index.83574.js');
const R37 = path.join(W, 'out/r37/app/assets/main/index.83574.js');

for (const [name, p] of [['ORIGINAL', ORIG], ['r37', R37]]) {
  if (!fs.existsSync(p)) { console.log(`\n${name}: 缺`); continue; }
  const s = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}  len=${s.length}`);

  // 所有 1e9
  const m1 = [...s.matchAll(/1e9/g)];
  console.log(`  1e9 出现: ${m1.length} 次 @ ${m1.map(x => x.index).join(',')}`);

  // 所有 "A4t=1e9" 或 "=1e9" 形式的赋值
  const re = /(\w+)\s*=\s*1e9/g;
  let m;
  const hits = [];
  while ((m = re.exec(s))) hits.push(`${m[1]}@${m.index}`);
  console.log(`  X=1e9 赋值: ${hits.join(', ')}`);

  // U3 和 d9g 的结构
  for (const fn of ['function U3()', 'function d9g()']) {
    const i = s.indexOf(fn);
    if (i < 0) { console.log(`  ${fn}: 未找到`); continue; }
    // 检查后面 200 字符里有没有 1e9
    const seg = s.slice(i, i + 260);
    const has = seg.includes('1e9');
    const emptied = /function \w+\(\)\s*\{\s*\}/.test(s.slice(i, i + 30));
    console.log(`  ${fn} @${i}  含1e9=${has}  已清空=${emptied}`);
    if (has) console.log(`     ${JSON.stringify(seg.slice(0, 200))}`);
  }

  // 所有 "for(;X!==N;)" + 1e9 的模式（定时炸弹家族）
  const bombs = [];
  const reB = /function\s+(\w+)\s*\(\)\s*\{[^{}]{0,400}1e9[^{}]{0,400}\}/g;
  let mb;
  while ((mb = reB.exec(s)) && bombs.length < 10) {
    bombs.push({ name: mb[1], at: mb.index, len: mb[0].length,
                 interval: /\((\w+),\s*(\w+)\)/.test(mb[0]) ? mb[0].match(/\((\w+),\s*(\w+)\)/).slice(1,3).join(',') : '-' });
  }
  console.log(`  含 1e9 的零参函数: ${bombs.length} 个`);
  for (const b of bombs) console.log(`    ${b.name} @${b.at} len=${b.len} intervalArgs=${b.interval}`);
}
