const fs = require('fs');
const path = require('path');

const OUT = 'D:\\bxs495';
const DELIVER = 'D:\\gh-deliver';

// 5 个需处理文件
const NEED = [
  'bkex/assets/main/index.83574.js',
  'bkex/assets/game/index.75181.js',
  'aeon/3.8/web-mobile/src/chunks/bundle.45ecb.js',
  'aeon/3.8/web-mobile/assets/aeon-script/index.1be1b.js',
  'commom_v3_1.0.10.js',
];

// 找每个文件在哪个版本目录里有产出（优先 bis_A_unflag_only，因为它 0 异常）
const ORDER = ['bis_A_unflag_only', 'gh-deliver-495', '0495_Boxing_King_Title_Match'];
const roots = [];
for (const d of ORDER) {
  // bis_* 在 D:\gh-deliver\
  const p1 = path.join(DELIVER, d, 'files');
  if (fs.existsSync(p1)) roots.push(p1);
  // 早期产物
  const p2 = path.join('D:\\gh-deliver', d, 'files');
  if (fs.existsSync(p2) && p2 !== p1) roots.push(p2);
}
// 也扫 gh-deliver 下所有 bis_*
for (const d of fs.readdirSync(DELIVER)) {
  if (!d.startsWith('bis_')) continue;
  const p = path.join(DELIVER, d, 'files');
  if (fs.existsSync(p)) roots.push(p);
}
// 本机副本
for (const p of ['C:\\Heisenberg\\gh-deliver-495\\files', 'C:\\Heisenberg\\0495_Boxing']) {
  if (fs.existsSync(p)) roots.push(p);
}

console.log('候选来源:');
for (const r of [...new Set(roots)]) console.log('  ' + r);

const uniqRoots = [...new Set(roots)];
const results = [];

for (const rel of NEED) {
  let found = null;
  for (const r of uniqRoots) {
    const p = path.join(r, rel);
    if (fs.existsSync(p)) { found = { root: r, file: p }; break; }
  }
  if (!found) {
    // 尝试按文件名模糊找
    for (const r of uniqRoots) {
      (function walk(d) {
        for (const e of fs.readdirSync(d, { withFileTypes: true })) {
          if (found) return;
          const p = path.join(d, e.name);
          if (e.isDirectory()) { walk(p); continue; }
          if (e.name === path.basename(rel)) {
            // 校验路径尾部
            if (p.replace(/\\/g, '/').endsWith(rel)) found = { root: r, file: p };
          }
        }
      })(r);
      if (found) break;
    }
  }
  results.push({ rel, found });
}

console.log('\n=== 各文件来源');
for (const r of results) {
  if (r.found) {
    const sz = fs.statSync(r.found.file).size;
    console.log(`  OK   ${r.rel}`);
    console.log(`       <- ${r.found.file}  (${sz} B)`);
  } else {
    console.log(`  MISS ${r.rel}`);
  }
}

// 复制到 processed/
let copied = 0;
for (const r of results) {
  if (!r.found) continue;
  const dst = path.join(OUT, 'processed', r.rel);
  fs.mkdirSync(path.dirname(dst), { recursive: true });
  fs.copyFileSync(r.found.file, dst);
  copied++;
}
console.log(`\n复制到 processed/: ${copied} / ${NEED.length}`);

// 用 A 基线的 manifest 覆盖整个 processed 目录的 manifest
const manA = path.join(DELIVER, 'bis_A_unflag_only', 'manifest.json');
if (fs.existsSync(manA)) {
  const m = JSON.parse(fs.readFileSync(manA, 'utf8'));
  m.note = 'processed/ 里是"已完成处理"的文件。主文件来自 bis_A_unflag_only（0 异常基线）。其余 4 个来自更早的全量处理产出，仅语法 PASS，未做运行验证。';
  m.present_in_processed = results.filter(r => r.found).map(r => r.rel);
  fs.writeFileSync(path.join(OUT, 'processed', 'manifest.json'),
                   JSON.stringify(m, null, 1), 'utf8');
  console.log('写出 processed/manifest.json');
}
