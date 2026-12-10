/**
 * 查 495 各站点 manifest 里这些静态资源的真实路径，确认索引为什么漏了它们。
 */
const fs = require('fs');
const path = require('path');

const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const GID = 495;
const NEEDLES = ['style.', 'polyfills.bundle', 'system.bundle', 'import-map'];

for (const site of ['full', 'full-heibao', 'client-en']) {
  const mp = path.join(BASE, 'games', String(GID), site, 'manifest.jsonl');
  console.log(`\n===== ${site}  ${fs.existsSync(mp) ? '' : '(缺)'}`);
  if (!fs.existsSync(mp)) continue;

  const lines = fs.readFileSync(mp, 'utf8').split('\n').filter(x => x.trim());
  console.log(`  行数 ${lines.length}`);

  let hitN = 0;
  for (const line of lines) {
    let d; try { d = JSON.parse(line); } catch (e) { continue; }
    const u = d.u || '';
    if (!NEEDLES.some(n => u.includes(n))) continue;
    hitN++;
    const sha = d.sha256 || '';
    const obj = path.join(BASE, 'objects', sha.slice(0, 2), sha);
    console.log(`  ${u}`);
    console.log(`     sha=${sha.slice(0, 16)}  obj=${fs.existsSync(obj) ? 'OK' : 'MISSING'}  len=${d.len}`);
  }
  if (!hitN) console.log('  (无匹配)');

  // 也打印前 8 条 URL，看看这站点的 URL 前缀是什么
  console.log('  样例 URL:');
  for (const line of lines.slice(0, 8)) {
    let d; try { d = JSON.parse(line); } catch (e) { continue; }
    if (d.u) console.log(`    ${d.u.slice(0, 120)}`);
  }
}
