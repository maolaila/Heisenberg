const fs = require('fs');
const p = 'C:\\Users\\pony\\.claude.json';
const d = JSON.parse(fs.readFileSync(p, 'utf8'));
console.log('userID    :', d.userID || '-');
console.log('machineID :', d.machineID || '-');
console.log('hasCompletedOnboarding:', d.hasCompletedOnboarding);
console.log('firstStartTime:', d.firstStartTime || '-');
console.log('projects:', d.projects ? Object.keys(d.projects).length : 0);
const oauth = (d.oauthAccount || d.claudeAiOauth || null);
if (oauth) console.log('oauthAccount:', JSON.stringify(oauth).slice(0, 200));
// 找任何含 email 的字段
function findEmail(obj, path = '', depth = 0) {
  if (depth > 3 || !obj || typeof obj !== 'object') return;
  for (const k of Object.keys(obj)) {
    const v = obj[k];
    if (typeof v === 'string' && v.includes('@')) {
      console.log(`  ${path}${k} = ${v}`);
    } else if (v && typeof v === 'object') {
      findEmail(v, path + k + '.', depth + 1);
    }
  }
}
console.log('--- fields containing @');
findEmail(d);
