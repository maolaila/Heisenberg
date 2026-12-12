/**
 * chk_owner.js: 检查 proto 键（混淆短名）在 INST_OWNER 表里能不能命中。
 * 如果命中不了，bridge 会走静态分支，等于没修。
 */
const fs = require('fs');
const path = require('path');

const KM = JSON.parse(fs.readFileSync('D:\\bxs495b\\tools\\apkeys.json', 'utf8'));
const proto = Object.keys(KM).filter(k => String(KM[k]) === '1');
console.log(`proto 键 ${proto.length}: ${proto.join(',')}`);

// 从 fix_bridge2.js 抽出 OWN 表
const src = fs.readFileSync('D:\\work-jobs\\bxs\\unpack\\fix_bridge2.js', 'utf8');
const m = src.match(/const INST_OWNER = \{([\s\S]*?)\};/);
if (!m) { console.log('找不到 INST_OWNER'); process.exit(1); }
const ownNames = [...m[1].matchAll(/(\w+):/g)].map(x => x[1]);
console.log(`\nINST_OWNER 里的名字 ${ownNames.length}: ${ownNames.slice(0, 15).join(',')}...`);

const hit = proto.filter(k => ownNames.includes(k));
const miss = proto.filter(k => !ownNames.includes(k));
console.log(`\n命中 ${hit.length}: ${hit.join(',')}`);
console.log(`未命中 ${miss.length}: ${miss.join(',')}`);

// 运行时：这些键真正指向什么？用静态映射反查（从 apkeys 旁边的数据看不出来，得看源码里的 s9J 调用）
const s = fs.readFileSync('D:\\bxs495b\\original\\app\\assets\\main\\index.83574.js', 'utf8');
console.log('\n=== 从源码找这些 proto 键对应的 s9J 调用');
for (const k of proto) {
  // 键是变量名，找 "s9J(<target>,<键或方法名>,<argc>,<expect>,<flag>)" 里 argc=1 且 flag=1 的
  // 太复杂，改为找 "s9J(" 后第 2 参是字面量字符串且 argc 为 1 的
  const re = new RegExp(`s9J\\s*\\(\\s*(\\w+)\\s*,\\s*"([^"]+)"\\s*,\\s*([^,]+)\\s*,`, 'g');
  let mm, found = null;
  while ((mm = re.exec(s))) {
    // 只关心 argc=1 的
    const argc = mm[3].trim();
    if (argc !== 'm6J[46]' && argc !== '1') continue;
    // 这个键是短名，不一定直接出现在这里；先都收集
  }
  break;
}

// 更直接：找 argc 为 1 的所有 s9J，打印方法名
console.log('\n=== 所有 argc=1 的 s9J（方法名为字面量）');
const re2 = /s9J\s*\(\s*(\w+)\s*,\s*"([^"]+)"\s*,\s*m6J\[46\]/g;
let m2, c = 0;
const meths = [];
while ((m2 = re2.exec(s)) && c < 60) {
  meths.push(m2[2]);
  c++;
}
console.log(`  共 ${c} 个: ${meths.join(',')}`);
