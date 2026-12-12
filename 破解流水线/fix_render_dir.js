/**
 * fix_render_dir.js: 让 render3.js 同时支持 files/ 和 processed/ 两种目录名。
 *
 * 原因：render3 原来只认 <workdir>/files/，而交接文件夹用的是 processed/。
 *       不改的话，交接方会以为在处理版上跑，其实跑的是原版（3 异常）。
 *
 * 用法: node fix_render_dir.js <render3.js 路径>
 */
const fs = require('fs');

const p = process.argv[2] || 'D:\\bxs495\\code\\render3.js';
if (!fs.existsSync(p)) { console.error('找不到 ' + p); process.exit(1); }

let t = fs.readFileSync(p, 'utf8');
const before = t;

// 1) useTreated 的判定：支持 processed/
t = t.replace(
  /const useTreated = WORK !== 'ORIGINAL' && fs\.existsSync\(path\.join\(WORK, 'files'\)\);/,
  `const FILES_DIR = fs.existsSync(path.join(WORK, 'files')) ? 'files'
  : (fs.existsSync(path.join(WORK, 'processed')) ? 'processed' : null);
const useTreated = WORK !== 'ORIGINAL' && FILES_DIR !== null;`
);

// 2) 取文件时用 FILES_DIR
t = t.replace(/path\.join\(WORK, 'files', p\)/g, "path.join(WORK, FILES_DIR, p)");

if (t === before) {
  console.log('未改动（可能已修过，或模式不匹配）');
  const hasFd = /FILES_DIR/.test(t);
  console.log('该文件已含 FILES_DIR:', hasFd);
} else {
  fs.writeFileSync(p, t, 'utf8');
  console.log('已修：支持 files/ 与 processed/');
}

// 语法自检
const cp = require('child_process');
const r = cp.spawnSync(process.execPath, ['--check', p], { encoding: 'utf8' });
console.log('语法:', r.status === 0 ? 'OK' : 'FAIL ' + (r.stderr || '').split('\n')[0]);

// 确认这两处
const final = fs.readFileSync(p, 'utf8');
console.log('含 FILES_DIR       :', /FILES_DIR/.test(final));
console.log("含 path.join(WORK, FILES_DIR, p):", /path\.join\(WORK, FILES_DIR, p\)/.test(final));
