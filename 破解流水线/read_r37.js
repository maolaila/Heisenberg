const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';

function show(rel, max = 4000) {
  const p = path.join(W, rel);
  if (!fs.existsSync(p)) { console.log(`\n### ${rel}  [缺]`); return; }
  const t = fs.readFileSync(p, 'utf8');
  console.log(`\n### ${rel}  (${t.length} chars)`);
  console.log(t.slice(0, max));
  if (t.length > max) console.log(`... [截断，共 ${t.length}]`);
}

// 1. 配方脚本
show('tools/build_render2.js', 6000);
