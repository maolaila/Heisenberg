const fs = require('fs');
const path = require('path');

const W = 'D:\\bxs495b';
const kp = path.join(W, 'tools', 'apkeys.json');
if (!fs.existsSync(kp)) { console.log('apkeys.json 缺'); process.exit(1); }

const km = JSON.parse(fs.readFileSync(kp, 'utf8'));
const keys = Object.keys(km);
console.log(`apkeys.json: ${keys.length} 个键`);

// 统计 proto 标记分布
const byProto = {};
for (const k of keys) {
  const v = String(km[k]);
  byProto[v] = (byProto[v] || 0) + 1;
}
console.log('proto 标记分布:', JSON.stringify(byProto));

console.log('\n=== proto=1 的键（receiver 风格）');
const p1 = keys.filter(k => String(km[k]) === '1');
console.log(`  共 ${p1.length} 个: ${p1.join(', ')}`);

console.log('\n=== proto=0 的键（前 20）');
const p0 = keys.filter(k => String(km[k]) !== '1');
console.log(`  共 ${p0.length} 个: ${p0.slice(0, 20).join(', ')}`);

// 检查 r50 里的 bridge 是否用了 proto 信息
const s = fs.readFileSync(path.join(W, 'out/r50/app/assets/main/index.83574.js'), 'utf8');
const bridgeEnd = s.indexOf('})();\nL6hQW[201298]');
const bridge = s.slice(0, bridgeEnd);
console.log('\n=== r50 的 bridge 里是否含 proto 分支');
console.log('  含 "proto" 字样 :', /proto/i.test(bridge));
console.log('  含 "KM="       :', bridge.includes('KM='));
console.log('  含 "arguments[0]" :', bridge.includes('arguments[0]'));
console.log('  bridge 长度     :', bridge.length);
console.log('\n  bridge 尾部 400:');
console.log(JSON.stringify(bridge.slice(-400)));
