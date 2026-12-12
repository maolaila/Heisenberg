#!/usr/bin/env node
'use strict';
// apply_preload.js - replace the old preload block at the head of a target file with a fresh one from gen_preload.js.
//
// Seam = FIRST "<sep>C[201298]" in the search window. Neither the old nor the generated preload contains that marker,
// so the first hit is always the preload/library boundary; later hits are library code and must not be cut.
// Idempotent: on an already-patched file the marker sits right after the new preload, so a rerun replaces it again.
const fs = require('fs'), os = require('os'), path = require('path'), cp = require('child_process');

const USAGE = 'usage: node apply_preload.js --target <path> --keys <keys.json|"a,b,c"> [--container L6hQW]\n' +
  '                        [--gen ./gen_preload.js] [--out <path>] [--in-place]\n' +
  '       node apply_preload.js --self-test [--gen ./gen_preload.js]';
const SEARCH_LIMIT = 200000;

function die(msg, code) { process.stderr.write('apply_preload: ' + msg + '\n'); process.exit(code); }
function fail(msg, code) { const e = new Error(msg); e.exitCode = code; throw e; }

function parseArgs(argv) {
  const o = { container: 'L6hQW', gen: './gen_preload.js', inPlace: false, selfTest: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    const val = () => { if (i + 1 >= argv.length) die(a + ' needs a value', 1); return argv[++i]; };
    if (a === '--target') o.target = val();
    else if (a === '--keys') o.keys = val();
    else if (a === '--container') o.container = val();
    else if (a === '--gen') o.gen = val();
    else if (a === '--out') o.out = val();
    else if (a === '--in-place') o.inPlace = true;
    else if (a === '--self-test') o.selfTest = true;
    else if (a === '-h' || a === '--help') { console.log(USAGE); process.exit(0); }
    else die('unknown argument: ' + a + '\n' + USAGE, 1);
  }
  if (!/^[A-Za-z_$][\w$]*$/.test(o.container)) die('--container must be a plain JS identifier', 1);
  if (!o.selfTest && (!o.target || o.keys === undefined)) die('--target and --keys are required\n' + USAGE, 1);
  return o;
}

// Returns { bodyStart, form, all } or null. bodyStart = index of the container name (start of the kept body);
// the separator ('\n' or ';') belongs to the old preload and is replaced by our own '\n'.
function findSeam(text, C) {
  const heads = [C + '[201298]', C + '["201298"]'];
  const scan = sep => {
    const hits = [];
    for (const h of heads)
      for (let i = text.indexOf(sep + h); i !== -1 && i <= SEARCH_LIMIT; i = text.indexOf(sep + h, i + 1)) hits.push(i + 1);
    return hits.sort((a, b) => a - b);
  };
  let hits = scan('\n'), form = 'newline';
  if (!hits.length) { hits = scan(';'); form = 'compact'; }
  if (hits.length) return { bodyStart: hits[0], form, all: hits };
  if (heads.some(h => text.startsWith(h))) return { bodyStart: 0, form: 'no-preload', all: [0] };
  return null;
}

function generate(o) {
  const genPath = path.resolve(o.gen);
  if (!fs.existsSync(genPath)) fail('generator not found: ' + genPath, 1);
  const g = cp.spawnSync(process.execPath, [genPath, '--keys', o.keys, '--container', o.container],
    { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  if (g.error || g.status !== 0) fail('generator failed (status ' + g.status + '): ' + (g.stderr || g.error), 1);
  const p = g.stdout.replace(/[\r\n]+$/, ''); // gen ends with '\n'; we join with exactly one
  if (!p.trim()) fail('generator produced empty output', 1);
  return p;
}

// Pure splice + all checks. Throws (with exitCode) on any problem; never writes.
function splice(text, o) {
  const seam = findSeam(text, o.container);
  if (!seam) fail('marker "\\n' + o.container + '[201298]" / ";' + o.container + '[201298]" not found in first ' +
    SEARCH_LIMIT + ' chars - nothing written', 2);
  const newPreload = generate(o);
  const result = newPreload + '\n' + text.slice(seam.bodyStart);
  try { new Function(result); } // compile only; nothing executed
  catch (e) { fail('result does not parse: ' + e.name + ': ' + e.message + ' - nothing written', 3); }
  const at = newPreload.length + 1;
  const before = Buffer.from(text.slice(seam.bodyStart), 'utf8'), after = Buffer.from(result.slice(at), 'utf8');
  if (!before.equals(after)) fail('kept body is NOT byte-identical to the original body - nothing written', 4);
  return { seam, newPreload, result, at, bodyBytes: before.length };
}

function selfTest(o) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'apply_preload_'));
  const C = o.container, lib = C + '[201298]=(function(){var a=1;return a;})();\n';
  const decoy = 'var z=2;\n' + C + '[201298].x=3;\n'; // later marker inside library code: must NOT be the seam
  const cases = [
    { name: 'normal', src: '(function(){try{var x=1;}catch(e){}})();\n' + lib + decoy, body: lib + decoy },
    { name: 'compact seam', src: '(function(){try{var x=1;}catch(e){}})();' + lib, body: lib },
    { name: 'no-preload', src: lib, body: lib },
  ];
  let bad = 0;
  for (const c of cases) {
    const why = [];
    try {
      const f = path.join(dir, c.name.replace(/\W+/g, '_') + '.js');
      fs.writeFileSync(f, c.src);
      const r = splice(fs.readFileSync(f, 'utf8'), Object.assign({}, o, { keys: 'a,b' }));
      if (r.result.slice(r.at) !== c.body) why.push('body mismatch');
      if (!r.result.startsWith(r.newPreload + '\n')) why.push('preload not at head');
      const again = splice(r.result, Object.assign({}, o, { keys: 'a,b' })).result;
      if (again !== r.result) why.push('not idempotent');
    } catch (e) { why.push(e.message); }
    if (why.length) bad++;
    console.log((why.length ? 'FAIL' : 'PASS') + '  ' + c.name + (why.length ? '  (' + why.join('; ') + ')' : ''));
  }
  fs.rmSync(dir, { recursive: true, force: true });
  console.log(bad ? bad + ' case(s) failed' : 'all ' + cases.length + ' cases passed');
  process.exit(bad ? 1 : 0);
}

const opts = parseArgs(process.argv.slice(2));
if (opts.selfTest) selfTest(opts);

let text, r;
try { text = fs.readFileSync(opts.target, 'utf8'); } catch (e) { die('cannot read target: ' + e.message, 1); }
try { r = splice(text, opts); } catch (e) { die(e.message, e.exitCode || 1); }

const { seam, newPreload, result, at } = r;
if (seam.all.length > 1) process.stderr.write('apply_preload: WARNING ' + seam.all.length +
  ' matches, using the first at offset ' + seam.all[0] + '; the others are at [' + seam.all.slice(1).join(', ') + ']\n');

const B = s => Buffer.byteLength(s, 'utf8'), show = JSON.stringify, s0 = seam.bodyStart;
const summary = [
  'seam form      : ' + seam.form,
  'splice offset  : old char ' + s0 + ' / byte ' + B(text.slice(0, s0)) + '  ->  new char ' + at + ' / byte ' + B(result.slice(0, at)),
  'old preload    : ' + B(text.slice(0, s0)) + ' bytes (incl. separator)',
  'new preload    : ' + B(newPreload) + ' bytes (+1 newline)',
  'total          : ' + B(text) + ' -> ' + B(result) + ' bytes',
  'body identical : true (' + r.bodyBytes + ' bytes, Buffer.equals)',
  'seam (before)  : ' + show(text.slice(Math.max(0, s0 - 40), s0)) + ' | ' + show(text.slice(s0, s0 + 40)),
  'seam (after)   : ' + show(result.slice(Math.max(0, at - 40), at)) + ' | ' + show(result.slice(at, at + 40)),
];

if (opts.out) fs.writeFileSync(opts.out, result);
else if (opts.inPlace) fs.writeFileSync(opts.target, result);
else process.stdout.write(result);

summary.push('output         : ' + (opts.out ? path.resolve(opts.out) : opts.inPlace ? path.resolve(opts.target) + ' (in place)' : 'stdout'));
process.stderr.write(summary.map(l => 'apply_preload: ' + l).join('\n') + '\n');
