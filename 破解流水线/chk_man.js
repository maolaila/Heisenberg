const fs = require('fs');
const path = require('path');

const man = 'D:\\gh-deliver\\bis_A_unflag_only\\manifest.json';
const m = JSON.parse(fs.readFileSync(man, 'utf8'));
console.log('manifest keys:', Object.keys(m));
console.log('files 数:', (m.files || []).length);
if (m.files && m.files[0]) {
  console.log('files[0] keys:', Object.keys(m.files[0]));
  console.log('files[0]:', JSON.stringify(m.files[0]).slice(0, 300));
}
console.log('\n所有 file path:');
for (const f of (m.files || [])) console.log('  ' + (f.path || f.rel || f.name || JSON.stringify(f).slice(0,80)));
