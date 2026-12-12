/**
 * sync_oauth.js: 只把 calc 的 .claude.json 里的 oauthAccount 替换成本机的。
 * 其余字段（projects 历史、machineID、cachedFeatureFlags）全部保留。
 */
const fs = require('fs');
const path = require('path');

const LOCAL = 'C:\\Users\\maola\\.claude.json';
const REMOTE = 'C:\\Users\\pony\\.claude.json';

const lo = JSON.parse(fs.readFileSync(LOCAL, 'utf8'));
const ro = JSON.parse(fs.readFileSync(REMOTE, 'utf8'));

const want = lo.oauthAccount;
if (!want) { console.error('本机没有 oauthAccount'); process.exit(1); }

console.log('=== 本机 oauthAccount');
console.log('  email   :', want.emailAddress);
console.log('  account :', want.accountUuid);
console.log('  org     :', want.organizationUuid);

console.log('\n=== calc 当前 oauthAccount');
if (ro.oauthAccount) {
  console.log('  email   :', ro.oauthAccount.emailAddress);
  console.log('  account :', ro.oauthAccount.accountUuid);
  console.log('  org     :', ro.oauthAccount.organizationUuid);
}

// 备份
const bak = REMOTE + '.bak-' + Date.now();
fs.copyFileSync(REMOTE, bak);
console.log('\n备份 ->', bak);

// 只替换 oauthAccount
ro.oauthAccount = want;

// 同时把 userID/machineID 对齐（保险）
if (lo.userID) ro.userID = lo.userID;
if (lo.machineID) ro.machineID = lo.machineID;

fs.writeFileSync(REMOTE, JSON.stringify(ro, null, 2), 'utf8');
console.log('已写入', REMOTE);

// 复核
const chk = JSON.parse(fs.readFileSync(REMOTE, 'utf8'));
console.log('\n=== 写入后');
console.log('  email   :', chk.oauthAccount.emailAddress);
console.log('  userID  :', chk.userID);
console.log('  projects:', chk.projects ? Object.keys(chk.projects).length : 0);
