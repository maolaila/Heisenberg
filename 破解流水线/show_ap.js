const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

const idx = src.indexOf('function a_p(');
console.log(`a_p @${idx}`);
let bstart = src.indexOf('{', idx);
let depth = 0, bend = -1;
for (let j = bstart; j < src.length; j++) {
  if (src[j] === '{') depth++;
  else if (src[j] === '}') { depth--; if (depth === 0) { bend = j; break; } }
}
const body = src.slice(idx, bend + 1);
console.log(`len=${body.length}\n`);
console.log(body);
