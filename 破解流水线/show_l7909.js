const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');
const lines = src.split('\n');

for (const ln of [7909, 9000, 7276]) {
  console.log(`\n===== 第 ${ln} 行`);
  for (let i = ln - 5; i < ln + 4 && i < lines.length; i++) {
    const mark = (i === ln - 1) ? '>>' : '  ';
    console.log(`${mark}${String(i+1).padStart(5)}: ${lines[i].slice(0, 230)}`);
  }
}
