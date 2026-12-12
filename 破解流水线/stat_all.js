const fs = require('fs');
const dirs = ['bis_A_unflag_only', 'bis_D_u3b', 'bis_E_noop', 'bis_F_opt'];
const rel = 'files/bkex/assets/main/index.83574.js';

for (const d of dirs) {
  const base = `D:/gh-deliver/${d}`;
  const p = `${base}/${rel}`;
  const hasMan = fs.existsSync(`${base}/manifest.json`);
  if (!fs.existsSync(p)) {
    console.log(`${d.padEnd(20)} 文件缺失  manifest=${hasMan}`);
    continue;
  }
  const t = fs.readFileSync(p, 'utf8');
  const opt = (t.match(/\[\d+\]\?\.\(\)/g) || []).length;
  const l6 = (t.match(/L6hQW\.L6\(\)\[\d+\]\(\)/g) || []).length;
  const s9j0 = (t.match(/s9J\s*\([^;]{0,200}?,\s*0\s*\)/g) || []).length;
  const u3 = /function U3\(\)\s*\{\s*\}/.test(t) ? 'EMPTY' : 'ORIG';
  console.log(`${d.padEnd(20)} len=${String(t.length).padStart(8)} manifest=${hasMan?'Y':'N'} ` +
              `s9J(...,0)=${s9j0} U3=${u3.padEnd(5)} opt=${String(opt).padStart(4)} L6[N]()=${l6}`);
}
