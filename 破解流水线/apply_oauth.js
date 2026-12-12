/**
 * apply_oauth.js: 把 oauth_local.json 里的 oauthAccount 写入 calc 的 .claude.json。
 * 只替换 oauthAccount / userID / machineID，保留 projects 历史。
 */
const fs = require('fs');

const LOCAL = 'D:\\work-jobs\\bxs\\unpack\\oauth_local.json';
const REMOTE = 'C:\\Users\\pony\\.claude.json';

const lo = JSON.parse(fs.readFileSync(LOCAL, 'utf8'));
const ro = JSON.parse(fs.readFileSync(REMOTE, 'utf8'));

console.log('=== 将写入');
console.log('  email  :', lo.oauthAccount.emailAddress);
console.log('  userID :', lo.userID);

console.log('\n=== calc 当前');
console.log('  email  :', ro.oauthAccount ? ro.oauthAccount.emailAddress : '-');
console.log('  userID :', ro.userID);

const bak = REMOTE + '.bak-' + Date.now();
fs.copyFileSync(REMOTE, bak);
console.log('\n备份 ->', bak);

ro.oauthAccount = lo.oauthAccount;
if (lo.userID) ro.userID = lo.userID;
if (lo.machineID) ro.machineID = lo.machineID;

fs.writeFileSync(REMOTE, JSON.stringify(ro, null, 2), 'utf8');

const chk = JSON.parse(fs.readFileSync(REMOTE, 'utf8'));
console.log('\n=== 写入后');
console.log('  email   :', chk.oauthAccount.emailAddress);
console.log('  userID  :', chk.userID);
console.log('  projects:', chk.projects ? Object.keys(chk.projects).length : 0, '个（应保留）');
