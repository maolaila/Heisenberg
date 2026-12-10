/**
 * 495 全量 AST 解包：按 manifest 处理所有 jscrambler 文件。
 * 输出到 gamehub-deliver 的新位置（D:\gh-deliver，不在 work-jobs 里）。
 */
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const UNPACK = 'D:\\work-jobs\\bxs\\unpack';
const BASE = 'D:\\gamehub-calc\\vendor-capture\\jili';
const MANIFEST = 'D:\\work-jobs\\bxs\\gamehub-deliver\\0495_Boxing_King_Title_Match\\manifest.json';
const OUTROOT = 'D:\\gh-deliver\\0495_Boxing_King_Title_Match';

const log = (s) => console.log(s);

function runOne(inp, outp) {
  const r = require('child_process').spawnSync(
    process.execPath,
    [path.join(UNPACK, 'ast_pipeline3.js'), inp, outp],
    { encoding: 'utf8', timeout: 600000, maxBuffer: 64 * 1024 * 1024 }
  );
  return {
    code: r.status,
    out: (r.stdout || '') + (r.stderr || ''),
  };
}

function main() {
  const man = JSON.parse(fs.readFileSync(MANIFEST, 'utf8'));
  const targets = man.files.filter(f =>
    f.class === 'jscrambler' && !f.path.endsWith('.json'));

  log(`目标 ${targets.length} 个 jscrambler 文件`);
  log(`输出根 ${OUTROOT}`);

  const filesDir = path.join(OUTROOT, 'files');
  fs.mkdirSync(filesDir, { recursive: true });

  const results = [];
  for (let i = 0; i < targets.length; i++) {
    const f = targets[i];
    const sha = f.original_sha256;
    const obj = path.join(BASE, 'objects', sha.slice(0, 2), sha);
    const rel = f.path;
    const dst = path.join(filesDir, rel);
    fs.mkdirSync(path.dirname(dst), { recursive: true });

    log(`\n[${i + 1}/${targets.length}] ${rel}`);
    if (!fs.existsSync(obj)) { log('  !! 缺文件'); continue; }

    const t0 = Date.now();
    const r = runOne(obj, dst);
    const el = ((Date.now() - t0) / 1000).toFixed(1);

    // 解析 report
    let rep = null;
    const m = r.out.match(/report: (\{.*\})/);
    if (m) { try { rep = JSON.parse(m[1]); } catch (e) {} }
    const syntaxOk = r.out.includes('最终语法 OK');

    for (const line of r.out.split('\n')) {
      if (line.trim()) log('  ' + line);
    }
    log(`  耗时 ${el}s`);

    results.push({ path: rel, sha, syntaxOk, elapsed: el, report: rep });
  }

  // 汇总 manifest
  const outMan = {
    gid: 495,
    game: 'Boxing_King_Title_Match',
    generated: new Date().toISOString(),
    engine: 'ast-babel',
    total_jscrambler: targets.length,
    handled: results.filter(r => r.syntaxOk).length,
    all_ok: results.every(r => r.syntaxOk),
    files: results.map(r => ({
      path: r.path,
      class: 'jscrambler',
      original_sha256: r.sha,
      action: 'replaced',
      syntax_ok: r.syntaxOk,
      elapsed_s: r.elapsed,
      pipeline: r.report,
    })),
  };
  fs.writeFileSync(path.join(OUTROOT, 'manifest.json'),
                   JSON.stringify(outMan, null, 1), 'utf8');

  // 同时保留非 jscrambler 的清单（用于验收文档）
  const others = man.files.filter(f => f.class !== 'jscrambler' || f.path.endsWith('.json'));
  fs.writeFileSync(path.join(OUTROOT, 'untouched.json'),
                   JSON.stringify({
                     note: '这些文件未处理（clean 或非 js）',
                     count: others.length,
                     files: others.map(f => ({ path: f.path, class: f.class,
                                               sha: f.original_sha256 })),
                   }, null, 1), 'utf8');

  log(`\n完成 ${outMan.handled}/${outMan.total_jscrambler}`);
  log(`manifest -> ${path.join(OUTROOT, 'manifest.json')}`);
}

main();
