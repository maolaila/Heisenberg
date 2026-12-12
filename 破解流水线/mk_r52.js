/**
 * mk_r52.js: flag=0（nuke 路径）+ 冻结序言 + proto-aware bridge
 *
 * 依据：
 *   r37 (flag=1)  bi=111111111  但 reduce 崩（旧简版 bridge）
 *   r51 (flag=1)  bi=000000000  proto-aware 一生效就触发 nuke
 *   Claude 测过：inject_freeze 能挡住 nuke（bi=111111111），但挡不住 DOM 破坏
 *
 * 这一版：flag=0 + 冻结 + proto-aware bridge，看三者一起是否可行。
 *
 * 做法：
 *   从原始文件重建：
 *     1. z_=1e9（U3）
 *     2. d9g: G7y=V0p -> 1e9
 *     3. flag 保持 0（不改 s9J）
 *     4. 前置冻结序言（非 configurable 内置）
 *     5. 前置 proto-aware bridge
 */
const fs = require('fs');
const vm = require('vm');

const W = 'D:\\bxs495b';
const SRC = W + '\\original\\app\\assets\\main\\index.83574.js';
const OUT = W + '\\out\\r52\\app\\assets\\main\\index.83574.js';

const KEYMAP = JSON.parse(fs.readFileSync(W + '\\tools\\apkeys.json', 'utf8'));

let s = fs.readFileSync(SRC, 'utf8');
console.log('原始:', s.length, 'chars');

// 1. U3: z_=m$k -> z_=1e9
if (!s.includes('z_=m$k;')) throw new Error('needle z_=m$k missing');
s = s.replace('z_=m$k;', 'z_=1e9;');
console.log('ok: z_=1e9 (U3)');

// 2. d9g: G7y=V0p -> G7y=1e9
const N2 = 'case 0:G7y=V0p;i6I=1;break;';
if (!s.includes(N2)) throw new Error('needle d9g missing');
s = s.replace(N2, 'case 0:G7y=1e9;i6I=1;break;');
console.log('ok: d9g G7y=1e9');

// 3. 访问器修复（f3 空桩 -> 只缓存真函数）
const N3 = 'case 9:p0[I1]=f3;return L6hQW[R1]();break;';
if (!s.includes(N3)) throw new Error('needle accessor missing: ' + N3);
s = s.replace(N3, 'case 9:var _rr=L6hQW[R1]();if(typeof _rr==="function")p0[I1]=_rr;return _rr;break;');
console.log('ok: accessor fix');

// 4+5. 前置：冻结序言 + bridge
const PRE = `(function(){
var G=(function(){try{return window;}catch(e){return this;}})();
// --- 冻结关键内置（非 configurable），挡 nuke
(function(){try{
var targets=[['Object'],['Array'],['String'],['Number'],['Boolean'],['Function'],['JSON'],['Math'],['Date'],['RegExp'],['Promise'],['Reflect']];
for(var i=0;i<targets.length;i++){var n=targets[i][0];var o=G[n];if(!o)continue;
try{var d=Object.getOwnPropertyDescriptor(G,n);if(d&&d.configurable){
Object.defineProperty(G,n,{value:o,writable:true,configurable:false,enumerable:d.enumerable});}}catch(_){}
try{var pk=['push','pop','shift','unshift','slice','splice','map','filter','forEach','reduce','reduceRight','indexOf','lastIndexOf','join','concat','reverse','sort','some','every','find','findIndex','includes','apply','call','bind'];
var P=o.prototype;if(P){for(var j=0;j<pk.length;j++){var k2=pk[j];if(typeof P[k2]!=='function')continue;
try{var dd=Object.getOwnPropertyDescriptor(P,k2);if(dd&&dd.configurable){
Object.defineProperty(P,k2,{value:P[k2],writable:true,configurable:false,enumerable:dd.enumerable});}}catch(_){}}}}catch(_){}
}}catch(_){}})();
// --- proto-aware bridge
var SL=Array.prototype.slice;
function _host(k){try{var H=[G,G.String,G.Array,G.Number,G.Boolean,G.Object,G.Math,G.JSON,G.Date,G.Function,G.RegExp,
G.Reflect,G.Proxy,G.Symbol,G.Map,G.Set,G.WeakMap,G.WeakSet,G.Promise,G.Error,G.ArrayBuffer,G.DataView,G.Uint8Array,
G.String&&G.String.prototype,G.Array&&G.Array.prototype,G.Number&&G.Number.prototype,G.Object&&G.Object.prototype,
G.Function&&G.Function.prototype,G.RegExp&&G.RegExp.prototype,G.Date&&G.Date.prototype];
for(var i=0;i<H.length;i++){try{if(H[i]&&typeof H[i][k]==="function")return H[i];}catch(_){}}}catch(_){}return null;}
var KM=${JSON.stringify(KEYMAP)};
var keys=Object.keys(KM);
for(var n=0;n<keys.length;n++){(function(k,isProto){try{
if(Object.prototype.hasOwnProperty.call(L6hQW,k))return;
Object.defineProperty(L6hQW,k,{configurable:true,enumerable:false,
get:function(){var h=_host(k);var m=h?h[k]:undefined;
return function(){
if(typeof m!=="function")return m;
if(arguments.length===0)return m;
if(isProto&&arguments.length>=1){
var t=arguments[0];
if(t!==null&&t!==undefined){var rm;try{rm=t[k];}catch(_x){rm=undefined;}
if(typeof rm!=="function")rm=m;
return rm.apply(t,SL.call(arguments,1));}
return m.apply(h,SL.call(arguments,1));}
return m.apply(h,arguments);};},
set:function(v){try{Object.defineProperty(L6hQW,k,{value:v,writable:true,configurable:true,enumerable:false});}catch(_s){}}});}catch(_e){}})(keys[n],String(KM[keys[n]]==="1"));}
})();
`;
s = PRE + s;

try {
  new vm.Script('(function(){' + s + '\n})');
  console.log('语法 OK');
} catch (e) {
  console.log('语法 FAIL: ' + e.message);
  process.exit(1);
}

fs.mkdirSync(require('path').dirname(OUT), { recursive: true });
fs.writeFileSync(OUT, s, 'utf8');
console.log('写出', OUT, s.length, 'chars');
console.log('flag=0（未改 s9J）, 冻结+bridge 已前置');
