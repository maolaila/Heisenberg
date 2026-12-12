#!/usr/bin/env node
'use strict';
// gen_preload.js - emit an ES5 preload snippet that installs lazy accessors for opaque keys on a container.
const fs = require('fs'), os = require('os'), path = require('path'), cp = require('child_process'), vm = require('vm');

const USAGE = 'usage: node gen_preload.js --keys <keys.json | "a,b,c"> [--out preload.js] [--container L6hQW] [--verify]';
const STATIC_NAMES = ['window', 'self', 'globalThis', 'global', 'Object', 'Function', 'Array', 'String', 'Number',
  'Boolean', 'Symbol', 'Math', 'JSON', 'Date', 'RegExp', 'Promise', 'Reflect', 'Error'];
const PROTO_NAMES = ['String', 'Array', 'Object', 'Number', 'Boolean', 'Function', 'Date', 'RegExp', 'Promise', 'Symbol'];

function die(msg) { process.stderr.write('gen_preload: ' + msg + '\n'); process.exit(2); }

function parseArgs(argv) {
  const o = { container: 'L6hQW', verify: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    const val = () => { if (i + 1 >= argv.length) die(a + ' needs a value'); return argv[++i]; };
    if (a === '--keys') o.keys = val();
    else if (a === '--out') o.out = val();
    else if (a === '--container') o.container = val();
    else if (a === '--verify') o.verify = true;
    else if (a === '-h' || a === '--help') { console.log(USAGE); process.exit(0); }
    else die('unknown argument: ' + a + '\n' + USAGE);
  }
  if (o.keys === undefined) die('--keys is required\n' + USAGE);
  // Must be a bare identifier: the snippet references it directly so a hoisted `var <name>` in the rest still binds.
  if (!/^[A-Za-z_$][\w$]*$/.test(o.container)) die('--container must be a plain JS identifier: ' + o.container);
  return o;
}

function loadKeys(spec) {
  let list;
  if (fs.existsSync(spec) && fs.statSync(spec).isFile()) {
    let data;
    try { data = JSON.parse(fs.readFileSync(spec, 'utf8')); } catch (e) { die('cannot parse ' + spec + ': ' + e.message); }
    if (Array.isArray(data)) list = data;
    else if (data && typeof data === 'object') list = Object.keys(data);
    else die(spec + ' must be a JSON array of strings or an object');
    list.forEach((k, i) => { if (typeof k !== 'string') die(spec + ': entry ' + i + ' is not a string'); });
  } else if (/\.json$/i.test(spec)) die('key file not found: ' + spec);
  else list = spec.split(',').map(s => s.trim()).filter(Boolean);
  return Array.from(new Set(list));
}

// JSON literal that is also safe for pre-ES2019 parsers (U+2028/2029) and inline <script> embedding.
function jsLiteral(v) {
  return JSON.stringify(v).replace(/[\u2028\u2029<]/g, c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
}

function generate(keys, C) {
  const L = [];
  L.push(';(function () {');
  L.push('  var T = (typeof ' + C + ' !== "undefined" && ' + C + ' !== null) ? ' + C + ' : (' + C + ' = {});');
  L.push('  if (typeof T !== "object" && typeof T !== "function") return;');
  L.push('  var KEYS = ' + jsLiteral(keys) + ';');
  L.push('  var STATIC = [], PROTO = [];');
  L.push('  function add(list, h) {');
  L.push('    if (h === null || h === undefined || h === T) return;');
  L.push('    for (var j = 0; j < list.length; j++) if (list[j] === h) return;');
  L.push('    list.push(h);');
  L.push('  }');
  STATIC_NAMES.forEach(n => L.push('  if (typeof ' + n + ' !== "undefined") add(STATIC, ' + n + ');'));
  PROTO_NAMES.forEach(n => L.push('  if (typeof ' + n + ' === "function") add(PROTO, ' + n + '.prototype);'));
  L.push('  var origDP = Object.defineProperty;');
  L.push('  var owned = (typeof Map === "function") ? new Map() : (function () {');
  L.push('    var o = {}, hp = Object.prototype.hasOwnProperty;');
  L.push('    return { has: function (k) { return hp.call(o, "$" + k); }, get: function (k) { return o["$" + k]; },');
  L.push('             set: function (k, v) { o["$" + k] = v; } };');
  L.push('  })();');
  L.push('  var busy = {};');
  L.push('  function probe(h, k) { try { return (k in h) ? { v: h[k] } : null; } catch (e) { return null; } }');
  L.push('  function lookup(k) {');
  L.push('    var i, p;');
  L.push('    for (i = 0; i < STATIC.length; i++) { p = probe(STATIC[i], k); if (p && typeof p.v === "function") return { v: p.v, h: STATIC[i], proto: false }; }');
  L.push('    for (i = 0; i < PROTO.length; i++) { p = probe(PROTO[i], k); if (p && typeof p.v === "function") return { v: p.v, h: PROTO[i], proto: true }; }');
  L.push('    for (i = 0; i < STATIC.length; i++) { p = probe(STATIC[i], k); if (p) return { v: p.v, h: STATIC[i], proto: false }; }');
  L.push('    return null;');
  L.push('  }');
  L.push('  function install(k) {');
  L.push('    if (Object.prototype.hasOwnProperty.call(T, k)) return;');
  L.push('    try {');
  L.push('      origDP(T, k, {');
  L.push('        configurable: true,');
  L.push('        enumerable: false,');
  L.push('        get: function () {');
  L.push('          if (owned.has(k)) return owned.get(k);');
  L.push('          if (busy["$" + k]) return undefined;');
  L.push('          var r;');
  L.push('          busy["$" + k] = true;');
  L.push('          try { r = lookup(k); } finally { busy["$" + k] = false; }');
  L.push('          if (!r) return undefined;');
  L.push('          var v = r.v;');
  L.push('          if (typeof v !== "function") return function () { return v; };');
  L.push('          if (r.proto) {');
  L.push('            return function () {');
  L.push('              var a = arguments;');
  L.push('              if (a.length === 0) return v;');
  L.push('              return v.apply(a[0], Array.prototype.slice.call(a, 1));');
  L.push('            };');
  L.push('          }');
  L.push('          return function () { return v.apply(r.h, arguments); };');
  L.push('        },');
  L.push('        set: function (v) { owned.set(k, v); }');
  L.push('      });');
  L.push('    } catch (e) { /* frozen / non-extensible container: skip */ }');
  L.push('  }');
  L.push('  for (var i = 0; i < KEYS.length; i++) install(KEYS[i]);');
  L.push('})();');
  return L.join('\n') + '\n';
}

function verify(snippet, C) {
  let ok = true;
  const tmp = path.join(os.tmpdir(), 'gen_preload_' + process.pid + '_' + Date.now() + '.js');
  fs.writeFileSync(tmp, snippet);
  const r = cp.spawnSync(process.execPath, ['--check', tmp], { encoding: 'utf8' });
  try { fs.unlinkSync(tmp); } catch (e) { /* ignore */ }
  if (r.status === 0) process.stderr.write('verify: node --check OK\n');
  else { ok = false; process.stderr.write('verify: node --check FAIL\n' + (r.stderr || r.error || '') + '\n'); }
  // Smoke tests in a bare VM context: plain run, and new Function(snippet + rest) where rest hoists the container.
  const tests = [
    ['bare vm run', () => vm.runInNewContext(snippet, {})],
    ['new Function(snippet + rest)', () => vm.runInNewContext('(new Function(S + "\\n" + R))()',
      { S: snippet, R: 'var ' + C + ' = ' + C + ';\nvar big = 1;' })],
  ];
  for (const [name, fn] of tests) {
    try { fn(); process.stderr.write('verify: ' + name + ' OK\n'); }
    catch (e) { ok = false; process.stderr.write('verify: ' + name + ' FAIL: ' + e.message + '\n'); }
  }
  return ok;
}

const opts = parseArgs(process.argv.slice(2));
const keys = loadKeys(opts.keys);
const snippet = generate(keys, opts.container);
if (opts.out) fs.writeFileSync(opts.out, snippet);
else process.stdout.write(snippet);
process.stderr.write('gen_preload: ' + keys.length + ' keys, container=' + opts.container +
  ', output=' + (opts.out ? path.resolve(opts.out) : 'stdout') + '\n');
if (opts.verify && !verify(snippet, opts.container)) process.exit(1);
