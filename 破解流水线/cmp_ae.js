const fs = require('fs');

const A = 'D:\\gh-deliver\\bis_A_unflag_only\\files\\bkex\\assets\\main\\index.83574.js';
const E = 'D:\\gh-deliver\\bis_E_noop\\files\\bkex\\assets\\main\\index.83574.js';

for (const [name, p] of [['A(unflag)', A], ['E(noop)', E]]) {
  if (!fs.existsSync(p)) { console.log(`\n${name}: 文件不存在`); continue; }
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n########## ${name}  len=${t.length}`);

  // unflag 是否保留
  const re0 = /s9J\s*\([^;]{0,200}?,\s*0\s*\)/g;
  console.log(`  残留 s9J(...,0): ${(t.match(re0) || []).length}`);

  // U3 状态
  const i = t.indexOf('function U3');
  if (i >= 0) {
    let b = t.indexOf('{', i);
    let d = 0, e = -1;
    for (let j = b; j < t.length; j++) {
      if (t[j] === '{') d++;
      else if (t[j] === '}') { d--; if (d === 0) { e = j; break; } }
    }
    const body = t.slice(i, e + 1);
    console.log(`  U3 长度 ${body.length}`);
    console.log(`  U3 内容: ${JSON.stringify(body.slice(0, 200))}`);
  } else {
    console.log('  未找到 function U3');
  }

  // L$(U3 残留
  console.log(`  残留 L$(U3 : ${(t.match(/L\$\(U3/g) || []).length}`);
  console.log(`  j9M=1e9 : ${(t.match(/j9M\s*=\s*1e9/g) || []).length}`);
}
