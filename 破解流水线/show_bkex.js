const fs = require('fs');
const path = require('path');

const dir = 'D:\\bxs495b\\tools';
for (const f of ['render3.js', 'early.js', 'stat_all.js']) {
  const p = path.join(dir, f);
  if (!fs.existsSync(p)) continue;
  const lines = fs.readFileSync(p, 'utf8').split('\n');
  console.log(`\n=== ${f}`);
  lines.forEach((L, i) => {
    if (L.includes('bkex')) console.log(`  ${String(i+1).padStart(4)}: ${L.trim().slice(0, 140)}`);
  });
}
