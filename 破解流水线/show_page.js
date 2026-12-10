const fs = require('fs');
const p = process.argv[2] || 'D:\\gamehub-calc\\vendor-capture\\jili\\games\\495\\page.html';
const c = fs.readFileSync(p, 'utf8');
console.log(`len=${c.length}`);

const re = /<script([^>]*)>([\s\S]*?)<\/script>/gi;
let m, i = 0;
while ((m = re.exec(c))) {
  i++;
  const attrs = m[1].trim();
  const body = m[2];
  console.log(`\n--- #${i} attrs=[${attrs}] len=${body.length}`);
  if (attrs && attrs.includes('src')) {
    console.log(`    EXTERNAL: ${attrs}`);
  } else {
    console.log(body.slice(0, 900));
  }
}
console.log(`\n总 script 块: ${i}`);

// 找所有 http(s) 和相对脚本
console.log('\n=== 所有 <script> 标签原文前 120 字符');
const re2 = /<script[^>]*>/gi;
let k = 0;
while ((m = re2.exec(c)) && k < 20) { console.log('  ' + m[0].slice(0, 140)); k++; }
