const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

const idx = src.indexOf('function a_p(');
let bstart = src.indexOf('{', idx);
let depth = 0, bend = -1;
for (let j = bstart; j < src.length; j++) {
  if (src[j] === '{') depth++;
  else if (src[j] === '}') { depth--; if (depth === 0) { bend = j; break; } }
}
const body = src.slice(idx, bend + 1);

// 找所有 n3T 的状态转移，重建状态图
console.log('=== 状态转移图');
const re = /case (\d+):([\s\S]*?)(?=case \d+:|$)/g;
let m;
const cases = [];
while ((m = re.exec(body))) {
  const id = parseInt(m[1], 10);
  const txt = m[2];
  const targets = [...txt.matchAll(/n3T\s*=\s*([^;]{1,60});/g)].map(x => x[1].trim());
  const cond = [...txt.matchAll(/n3T\s*=\s*([^;]*?\?[^;]*?);/g)].map(x => x[1].trim());
  cases.push({ id, targets, hasReturn: /return/.test(txt), hasThrow: /throw/.test(txt) });
}
for (const c of cases) {
  console.log(`  case ${String(c.id).padStart(3)} -> ${JSON.stringify(c.targets)}${c.hasReturn?' [RETURN]':''}${c.hasThrow?' [THROW]':''}`);
}

// g9u[89] 和 g9u[4] 的赋值
console.log('\n=== g9u[89] / g9u[4] 的赋值');
for (const k of [89, 4, 94, 47, 52]) {
  const pat = new RegExp(`g9u\\[${k}\\]\\s*=\\s*([^;]{1,80});`, 'g');
  const hits = [...body.matchAll(pat)].map(x => x[1].trim());
  console.log(`  g9u[${k}] 赋值 ${hits.length} 处: ${JSON.stringify(hits.slice(0,6))}`);
}
