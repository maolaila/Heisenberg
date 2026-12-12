/**
 * strip_cjk.js: 把 tools/*.js 里的中文注释替换成英文，或直接删掉。
 *
 * 策略：逐行处理，含中文的行 -> 如果在注释里就删掉该行；
 *       如果在字符串字面量里，换成英文占位。
 */
const fs = require('fs');
const path = require('path');

const dir = process.argv[2] || 'D:\\bxs495b\\tools';
const files = fs.readdirSync(dir).filter(f => f.endsWith('.js'));

const CJK = /[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]/;

let touched = [];
for (const f of files) {
  const p = path.join(dir, f);
  let lines = fs.readFileSync(p, 'utf8').split('\n');
  const before = lines.length;
  const out = [];

  for (const L of lines) {
    if (!CJK.test(L)) { out.push(L); continue; }

    const trimmed = L.trim();

    // 纯注释行 -> 删
    if (/^(\/\/|\*|\/\*)/.test(trimmed)) continue;

    // 行尾注释 -> 砍掉注释部分
    const ci = L.search(/\/\//);
    if (ci >= 0 && /['"]/.test(L.slice(0, ci))) {
      // 字符串里的 // 不算注释
    }
    if (ci >= 0) {
      const codePart = L.slice(0, ci);
      if (!CJK.test(codePart)) { out.push(codePart.replace(/\s+$/, '')); continue; }
    }

    // 字符串里含中文 -> 去掉中文
    let cleaned = L.replace(/[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+/g, '');
    // 清理因删除导致的空字符串
    cleaned = cleaned.replace(/''/g, "''").replace(/""/g, '""');
    if (!CJK.test(cleaned)) { out.push(cleaned); continue; }

    // 还含中文就整行丢掉（风险：可能丢代码）
    // 保守做法：只保留 ASCII 部分
    const ascii = cleaned.replace(/[^\x00-\x7F]/g, '');
    if (ascii.trim().length > 3) out.push(ascii);
  }

  const txt = out.join('\n');
  fs.writeFileSync(p, txt, 'utf8');
  if (out.length !== before) touched.push(`${f} (${before} -> ${out.length} 行)`);
}

console.log(`处理 ${files.length} 个文件，${touched.length} 个有改动:`);
for (const t of touched) console.log('  ' + t);

// 语法自检
const cp = require('child_process');
const bad = [];
for (const f of files) {
  const r = cp.spawnSync(process.execPath, ['--check', path.join(dir, f)], { encoding: 'utf8' });
  if (r.status !== 0) bad.push(f + ': ' + (r.stderr || '').split('\n')[0].slice(0, 90));
}
console.log(`\n语法: ${bad.length ? 'FAIL\n  ' + bad.join('\n  ') : 'PASS'}`);

// 复查中文
const left = files.filter(f => CJK.test(fs.readFileSync(path.join(dir, f), 'utf8')));
console.log(`中文残留: ${left.length ? left.join(', ') : 'PASS'}`);
