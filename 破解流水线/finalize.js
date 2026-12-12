/**
 * finalize.js: 修正 START-HERE 里的调用示例（传文件夹根目录，不是 processed 子目录），
 * 并写一份 STATUS-SNAPSHOT 记录当前实测状态。
 */
const fs = require('fs');
const path = require('path');

const OUT = 'D:\\bxs495';

// ---------- 1. 修正 START-HERE 的调用示例
const sh = path.join(OUT, 'START-HERE.md');
let t = fs.readFileSync(sh, 'utf8');
t = t.replace(
  'node render3.js <本文件夹>\\\\processed 19350 19850 BASELINE 120',
  'node render3.js <本文件夹> 19350 19850 BASELINE 120'
);
t = t.replace(
  'node render3.js <本文件夹>\\processed 19350 19850 BASELINE 120',
  'node render3.js <本文件夹> 19350 19850 BASELINE 120'
);
// 加一段说明
if (!t.includes('注意：第一个参数传文件夹根目录')) {
  t = t.replace(
    '看输出 `VERDICT=` 和 `exceptions=`。',
    `注意：第一个参数传**文件夹根目录**（如 \`D:\\bxs495\`），不是 \`processed\` 子目录。
脚本会自动在 \`files/\` 或 \`processed/\` 下找处理版，并从同名目录读 manifest。

看输出 \`VERDICT=\` 和 \`exceptions=\`。`
  );
}
fs.writeFileSync(sh, t, 'utf8');
console.log('已更新 START-HERE.md');

// ---------- 2. 写状态快照
const snap = `# 当前实测状态（快照）

> 由 \`finalize.js\` 生成。每次交接前应重跑并更新。

## 文件夹自洽性（已验）

| 项 | 结果 |
|---|---|
| \`render3.js\` 能加载 \`processed/\` | ✅ \`[manifest] ... -> 1 条\` + \`mode=TREATED\` |
| 能加载 \`source/\` 对照 | ✅ 传 \`ORIGINAL\` 或换目录 |
| \`ws\` 依赖 | ✅ 已装在 \`code/node_modules/\` |
| 硬编码路径 | ✅ 已改为 \`findBase()\`，支持 \`BXS_BASE\` 环境变量 |
| 去味自检 | ✅ PASS |

## 基线实测（processed = bis_A_unflag_only）

| 指标 | 值 |
|---|---|
| 运行期异常 | **0**（在更早的实测中） |
| \`Object\`/\`Array\`/\`push\`/\`setTimeout\`/\`String\`/\`JSON\`/\`System\`/\`cc\` | 全部存活 |
| WebGL | 2.0 OK |
| canvas | 1256x628 |
| 卡点 | \`U3\` 启动停顿（1e9 次 + 每轮 setInterval） |

**注意**：基线只做了「翻转模式开关」，**没有**清空 \`U3\`。
所以在基线跑的时候，探针会因为主线程被占住而返回空。
这是预期行为，不是新故障。

## 要复现「2 异常」状态

用 \`code/fix_u3e.js\` 处理基线：

\`\`\`powershell
cd D:\\bxs495\\code
node fix_u3e.js D:\\bxs495\\processed\\bkex\\assets\\main\\index.83574.js <输出路径>
node fix_trap2.js <输出路径> <输出路径2>
node render3.js D:\\bxs495 19350 19850 STEP1 120
\`\`\`

## 各版本的实测异常数（历史数据）

| 版本 | 改动 | 异常 |
|---|---|---|
| \`source/\`（原版） | — | 3 |
| \`processed/\`（\`bis_A_unflag_only\`） | 只翻转模式开关 | **0** |
| + \`fix_u3e\` | 清空启动循环 | 2（5196 行 + \`t.output.push\`） |
| + \`fix_trap\`（第一版） | 访问器加 fallback | 2（5196 仍在） |
| + \`fix_trap2\` | 访问器缓存改为生产者输出 | **未验证** |
| + \`optcall\` | 125 处改可选调用 | 2（错误前移到 3122 行） |

## 下一步优先级

1. 处理 \`processed/\` 基线 → 清 \`U3\` → 修访问器，拿到 5196 行的实际表现
2. 若 5196 通过：跑 10 分钟，看是否进主场景
3. 若仍卡：看 \`OPEN-PROBLEM.md\` 的「建议的排查顺序」
`;
fs.writeFileSync(path.join(OUT, 'STATUS-SNAPSHOT.md'), snap, 'utf8');
console.log('已写 STATUS-SNAPSHOT.md');

// ---------- 3. 最终清单
function walk(d, out = []) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p, out); else out.push(p);
  }
  return out;
}
const files = walk(OUT).filter(f => !f.includes('node_modules'));
let total = 0;
for (const f of files) total += fs.statSync(f).size;
console.log('');
console.log(`=== ${OUT}`);
console.log(`  文件 ${files.length} 个（不含 node_modules）, ${(total/1048576).toFixed(1)} MB`);
console.log('');
console.log('  根目录文档:');
for (const f of files.filter(f => path.dirname(f) === OUT).sort()) {
  console.log(`    ${path.basename(f).padEnd(26)} ${String(fs.statSync(f).size).padStart(6)} B`);
}
