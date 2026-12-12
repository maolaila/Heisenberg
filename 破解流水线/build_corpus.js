/**
 * build_corpus.js: 把所有切片问答整理成训练语料。
 *
 * 来源：
 *   D:\bxs495b\slices\*.answer.md + *.prompt.txt
 *   D:\slice-sandbox*\ 下的产出
 *
 * 输出：
 *   C:\Heisenberg\语料库\slices.jsonl   每条一行
 *   C:\Heisenberg\语料库\code\*.js      抽出的代码
 *   C:\Heisenberg\语料库\INDEX.md       索引
 */
const fs = require('fs');
const path = require('path');

const OUT = 'C:\\Heisenberg\\语料库';
const SRC_SLICES = 'D:\\bxs495b\\slices';
const SANDBOXES = ['D:\\slice-sandbox', 'D:\\slice-sandbox2',
                   'D:\\slice-sandbox3', 'D:\\slice-sandbox4'];

function mk(p) { fs.mkdirSync(p, { recursive: true }); }
mk(OUT);
mk(path.join(OUT, 'code'));

// 结果标签（人工标注，从实测来）
const OUTCOMES = {
  'loop-shape':          { ok: true,  note: '42分钟判断与实测一致；给出 started 守卫' },
  'which-1e9':           { ok: true,  note: '确认只有 2 个真炸弹' },
  'wrap-reduce':         { ok: true,  note: '错误从 1:1776 前移到 1:12212' },
  'iife-check':          { ok: true,  note: '识别为取全局对象' },
  'dynamic-key':         { ok: false, note: 'cwd 在项目目录被拒' },
  'dynamic-key2':        { ok: true,  note: '换空 cwd 后成功，指出 setter + if(!r)return undefined' },
};

const rows = [];

// ---- 从 slices 目录收
if (fs.existsSync(SRC_SLICES)) {
  const files = fs.readdirSync(SRC_SLICES);
  const ids = new Set();
  for (const f of files) {
    const m = f.match(/^(.+)\.(answer\.md|prompt\.txt|code\.js)$/);
    if (m) ids.add(m[1]);
  }
  for (const id of ids) {
    const promptP = path.join(SRC_SLICES, id + '.prompt.txt');
    const answerP = path.join(SRC_SLICES, id + '.answer.md');
    const codeP = path.join(SRC_SLICES, id + '.code.js');

    const prompt = fs.existsSync(promptP) ? fs.readFileSync(promptP, 'utf8') : '';
    const answer = fs.existsSync(answerP) ? fs.readFileSync(answerP, 'utf8') : '';
    const code = fs.existsSync(codeP) ? fs.readFileSync(codeP, 'utf8') : '';

    if (!prompt && !answer) continue;

    // 抽 answer 里的代码块
    let answerCode = code;
    if (!answerCode && answer) {
      const mm = answer.match(/```(?:js|javascript)?\s*\n([\s\S]*?)```/);
      if (mm) answerCode = mm[1].trim();
    }

    const oc = OUTCOMES[id] || { ok: null, note: '' };

    if (answerCode) {
      fs.writeFileSync(path.join(OUT, 'code', id + '.js'), answerCode, 'utf8');
    }

    rows.push({
      id,
      source: 'slice',
      prompt_chars: prompt.length,
      answer_chars: answer.length,
      has_code: !!answerCode,
      code_file: answerCode ? `code/${id}.js` : null,
      outcome_ok: oc.ok,
      outcome_note: oc.note,
      prompt,
      answer: answer.slice(0, 8000),
    });
  }
}

// ---- 从沙箱收（工具生成类）
const TOOL_EVENTS = [
  { id: 'gen_preload',      sb: 1, file: 'gen_preload.js',  ok: true,  note: '140行，三验通过' },
  { id: 'apply_preload',    sb: 2, file: 'apply_preload.js', ok: true,  note: '138行，3 fixture 自测 PASS，主动指出规格缺陷' },
  { id: 'diag_s1',          sb: 3, file: 'diag_s1.js',       ok: true,  note: '20KB 运行时诊断器' },
];

for (const t of TOOL_EVENTS) {
  const sb = SANDBOXES[t.sb];
  const p = path.join(sb, t.file);
  if (!fs.existsSync(p)) continue;
  const code = fs.readFileSync(p, 'utf8');
  fs.writeFileSync(path.join(OUT, 'code', t.id + '.js'), code, 'utf8');
  rows.push({
    id: t.id,
    source: 'toolgen',
    prompt_chars: 0,
    answer_chars: 0,
    has_code: true,
    code_file: `code/${t.id}.js`,
    outcome_ok: t.ok,
    outcome_note: t.note,
    prompt: '',
    answer: '',
  });
}

// ---- 写 jsonl
const jsonl = path.join(OUT, 'slices.jsonl');
fs.writeFileSync(jsonl, rows.map(r => JSON.stringify(r)).join('\n') + '\n', 'utf8');

// ---- 写索引
const lines = [
  '# 语料库索引',
  '',
  `生成时间: ${new Date().toISOString()}`,
  '',
  '## 统计',
  '',
  `| 项 | 数 |`,
  `|---|---|`,
  `| 总条目 | ${rows.length} |`,
  `| 含代码 | ${rows.filter(r => r.has_code).length} |`,
  `| 成功 | ${rows.filter(r => r.outcome_ok === true).length} |`,
  `| 失败 | ${rows.filter(r => r.outcome_ok === false).length} |`,
  '',
  '## 条目',
  '',
  '| id | 来源 | 代码 | 结果 | 备注 |',
  '|---|---|---|---|---|',
];
for (const r of rows) {
  const ok = r.outcome_ok === true ? '✅' : (r.outcome_ok === false ? '❌' : '?');
  lines.push(`| \`${r.id}\` | ${r.source} | ${r.has_code ? '有' : '无'} | ${ok} | ${r.outcome_note} |`);
}

lines.push('');
lines.push('## 用途');
lines.push('');
lines.push('微调本地模型时的训练数据：');
lines.push('- 输入：`prompt`（去味后的 20-40 行片段 + 问题）');
lines.push('- 输出：`answer` / `code_file`（Claude 的方案）');
lines.push('- 标签：`outcome_ok`（实测是否真的修好）');
lines.push('');
lines.push('**只保留成功的做正样本，失败的做负样本。**');

fs.writeFileSync(path.join(OUT, 'INDEX.md'), lines.join('\n'), 'utf8');

console.log(`语料库: ${OUT}`);
console.log(`  条目 ${rows.length}（成功 ${rows.filter(r => r.outcome_ok === true).length}，失败 ${rows.filter(r => r.outcome_ok === false).length}）`);
console.log(`  含代码 ${rows.filter(r => r.has_code).length}`);
console.log(`  slices.jsonl ${fs.statSync(jsonl).size} B`);
