const fs = require('fs');
const path = require('path');

const OUT = 'D:\\bxs495b';
const p = path.join(OUT, 'notes', 'ISSUE.md');
let t = fs.readFileSync(p, 'utf8');

if (!t.includes('## Known inconsistency')) {
  t += `

## Known inconsistency (found round 1b)

\`FACTS.md\` says the startup loop was emptied. The copy in \`build/\` still has it.
That copy only had the mode flag flipped.

So the current \`build/\` tree:
- mode flag: flipped (built-ins stay alive, 0 exceptions)
- startup loop: **not fixed** -> main thread pegged for the whole run, all probes time out
- accessor: **not fixed**

Consequence: \`build/\` currently hangs rather than throwing, so the documented
\`5196\` failure cannot be observed from it. To see that failure, the startup-loop fix must
be applied first.

## Next candidate

Apply, in order, to a copy of \`build/\`:
1. startup-loop fix (empty the loop body)
2. accessor fix (cache the real producer output, not the null stub)

Then measure. Expect: hang gone, responsive probes, and either a throw at a specific line
(progress) or a render.
`;
  fs.writeFileSync(p, t, 'utf8');
  console.log('已追加"已知矛盾"到 notes/ISSUE.md');
} else {
  console.log('已存在，跳过');
}

// 同时更新 CHECKLIST 里那一条
const cp = path.join(OUT, 'notes', 'CHECKLIST.md');
let c = fs.readFileSync(cp, 'utf8');
if (!c.includes('build/ still spins')) {
  c = c.replace(
    '| no control-flow state machines on the startup path | `open` | still present; full rewrite measured as harmful (99 -> 9 properties) |',
    '| no control-flow state machines on the startup path | `open` | still present; full rewrite measured as harmful (99 -> 9 properties); note: `build/` still spins (startup loop not emptied in that copy) |'
  );
  fs.writeFileSync(cp, c, 'utf8');
  console.log('已更新 CHECKLIST');
}
