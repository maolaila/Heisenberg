const fs = require('fs');
const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');
const lines = src.split('\n');
const ln = parseInt(process.argv[3] || '5223', 10);

console.log(`=== 第 ${ln} 行附近`);
for (let i = ln - 8; i < ln + 8 && i < lines.length; i++) {
  const mark = (i === ln - 1) ? '>>' : '  ';
  console.log(`${mark}${String(i+1).padStart(5)}: ${lines[i].slice(0, 230)}`);
}

// 5223 行第 42 列附近的具体表达式（该行是 eval(...)）
const line = lines[ln - 1] || '';
console.log(`\n该行第 42 列附近: ${JSON.stringify(line.slice(20, 160))}`);
