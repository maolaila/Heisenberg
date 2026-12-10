const fs = require('fs');
const path = require('path');

const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const GAMES = path.join(BASE, 'games');

console.log('=== 495 各站点里含 aeond/versions 的条目');
for (const site of ['full', 'full-heibao', 'client-en']) {
  const mp = path.join(GAMES, '495', site, 'manifest.jsonl');
  if (!fs.existsSync(mp)) continue;
  const lines = fs.readFileSync(mp, 'utf8').split('\n').filter(x => x.trim());
  let hit = 0;
  for (const ln of lines) {
    if (!/aeond|versions\.json/i.test(ln)) continue;
    let d; try { d = JSON.parse(ln); } catch (e) { continue; }
    const sha = d.sha256 || '';
    const obj = sha ? path.join(BASE, 'objects', sha.slice(0, 2), sha) : null;
    const ok = obj && fs.existsSync(obj);
    console.log(`  [${site}] ${String(d.u).slice(0, 110)}`);
    console.log(`        sha=${sha.slice(0,12)} len=${d.len} obj=${ok ? 'OK' : 'MISSING'}`);
    hit++;
    if (hit >= 5) break;
  }
  if (!hit) console.log(`  [${site}] 无`);
}

console.log('\n=== 其他 gid 是否采过 versions.json');
const gids = fs.readdirSync(GAMES).filter(n => /^\d+$/.test(n)).slice(0, 200);
let found = 0;
for (const gid of gids) {
  for (const site of ['full', 'full-heibao', 'client-en']) {
    const mp = path.join(GAMES, gid, site, 'manifest.jsonl');
    if (!fs.existsSync(mp)) continue;
    let txt;
    try { txt = fs.readFileSync(mp, 'utf8'); } catch (e) { continue; }
    const m = txt.match(/\{[^\n]*versions\.json[^\n]*\}/);
    if (m) {
      console.log(`  gid=${gid} site=${site}: ${m[0].slice(0, 170)}`);
      found++;
      break;
    }
  }
  if (found >= 6) break;
}
if (!found) console.log('  无');
