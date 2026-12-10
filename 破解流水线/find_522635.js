const fs = require('fs');
const parser = require('@babel/parser');
const traverse = require('@babel/traverse').default;
const generate = require('@babel/generator').default;

const P = process.argv[2];
const src = fs.readFileSync(P, 'utf8');

// L6() 返回 L6hQW[522635].H6p7AnO
// 所以 L6() 返回的就是 H6p7AnO 的值。
// L6()[9] 意思是 H6p7AnO[9]，然后调用。
// 所以 H6p7AnO 必须是一个"装着函数的对象/数组"。

console.log('=== 找 522635 的所有出现');
let pos = 0, k = 0;
while ((pos = src.indexOf('522635', pos)) >= 0 && k < 10) {
  const ctx = src.slice(Math.max(0, pos - 160), pos + 200).replace(/\s+/g, ' ');
  console.log(`\n@${pos}: ...${ctx}...`);
  pos += 6; k++;
}
