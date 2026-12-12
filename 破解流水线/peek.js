const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';

// PROGRESS
const p = path.join(W, 'notes', 'PROGRESS.md');
if (fs.existsSync(p)) {
  console.log('=== notes/PROGRESS.md');
  console.log(fs.readFileSync(p, 'utf8'));
} else console.log('PROGRESS 缺失');

// out/
const o = path.join(W, 'out');
if (fs.existsSync(o)) {
  console.log('\n=== out/ 候选');
  for (const d of fs.readdirSync(o)) {
    const dp = path.join(o, d);
    if (!fs.statSync(dp).isDirectory()) continue;
    const files = [];
    (function walk(x) {
      for (const e of fs.readdirSync(x, { withFileTypes: true })) {
        const q = path.join(x, e.name);
        if (e.isDirectory()) walk(q); else files.push(q);
      }
    })(dp);
    const main = files.find(f => /main.*index.*\.js$/.test(f) || /index\.83574\.js$/.test(f));
    const mtime = Math.max(...files.map(f => fs.statSync(f).mtimeMs));
    console.log(`  ${d}/  ${files.length} 文件  ${((Date.now()-mtime)/60000).toFixed(0)} 分钟前` +
                (main ? `  main=${fs.statSync(main).size} B` : ''));
  }
}

// tools 最近改动
const t = path.join(W, 'tools');
if (fs.existsSync(t)) {
  console.log('\n=== tools 最近改动的（前 6）');
  fs.readdirSync(t)
    .filter(f => /\.(js|md)$/.test(f))
    .map(f => ({ f, m: fs.statSync(path.join(t, f)).mtimeMs }))
    .sort((a, b) => b.m - a.m)
    .slice(0, 6)
    .forEach(x => console.log(`  ${x.f.padEnd(28)} ${((Date.now()-x.m)/60000).toFixed(0)} 分钟前`));
}

// 日志最后一段
const L = 'D:\\work-jobs\\bxs\\handoff\\driver';
if (fs.existsSync(L)) {
  const lf = fs.readdirSync(L).filter(f => /^l2-.*\.md$/.test(f)).sort().pop();
  if (lf) {
    console.log(`\n=== 最近日志 ${lf} 尾部`);
    const txt = fs.readFileSync(path.join(L, lf), 'utf8');
    console.log(txt.slice(-1800));
  }
}
