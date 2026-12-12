/*
 * diag_s1.js - trace every touch of L6hQW["s1"] (ES5, no dependencies).
 * Load or paste it BEFORE any other script on the page.
 *
 * Output:  one "[T-s1] ..." line per event, then one "[T-s1-SUMMARY]" object.
 * Exposed: window.__s1diag = { events, summary, finish() }   (call finish() to end early)
 *
 * Every function that can be on the stack while page code runs is named __s1d_*,
 * so stack filtering also works when this code is pasted inline (no own file name).
 */
(function () {
  // ---------------------------------------------------------------- config
  var KEY = 's1';
  var GLOBAL_NAME = 'L6hQW';
  var WINDOW_MS = 5000;       // diagnostic window, counted from the moment T is found
  var T_WAIT_MS = 10000;      // give up waiting for T after this long
  var T_POLL_MS = 10;
  var DESC_POLL_MS = 50;
  var CAP = 500;              // max stored events AND max console lines
  var KEEP_ACCESSOR = true;   // leave the logging accessor on T.s1 after the window
  var MINE_HINT = '';         // optional: substring of your preload's URL to tell your defines apart.
                              // Empty = recognise yours by signature (get+set, configurable, non-enumerable).
  var SELF_FILE = 'diag_s1.js';

  // ---------------------------------------------------------------- originals
  var G = typeof window !== 'undefined' ? window : (function () { return this; })();
  if (G.__s1diag) return;     // already installed
  var C = G.console || {};
  var clog = C.log || function () {};
  var ctrace = C.trace || clog;
  var O = Object, OP = Object.prototype;
  var R = typeof Reflect !== 'undefined' ? Reflect : null;
  var oDP = O.defineProperty, oDPs = O.defineProperties;
  var oGOPD = O.getOwnPropertyDescriptor, oGOPDs = O.getOwnPropertyDescriptors;
  var oHOP = OP.hasOwnProperty;
  var oDG = OP.__defineGetter__, oDS = OP.__defineSetter__;
  var rDP = R && R.defineProperty, rHas = R && R.has, rGOPD = R && R.getOwnPropertyDescriptor;
  var t0 = Date.now();

  // ---------------------------------------------------------------- state
  var T = null, tFound = 0, done = false, busy = 0;
  var inner = null;          // T.s1's real descriptor (what it would be without our wrapper); null = absent
  var innerMine = false;     // inner looks like the preload accessor
  var wrapped = false;       // our logging accessor is currently installed on T
  var events = [], lines = 0, seq = 0, first = null, last = null;
  var pend = [];             // s1 defines on objects that may later turn out to be T
  var hooks = [];
  var tPoll = null, dPoll = null, endTimer = null;
  var n = { descWrites: 0, reads: 0, writes: 0, deletes: 0, presence: 0, otherDefines: 0, undefReads: 0 };
  var h = { everDef: false, delAfterDef: false, fnWrite: false, fnDefine: false,
            mineDefine: false, libDefine: false, otherFn: 0 };
  var firstBad = null, lastBad = null;

  // ---------------------------------------------------------------- helpers
  function __s1d_out(a, b) {
    busy++;
    try { if (arguments.length > 1) clog.call(C, a, b); else clog.call(C, a); } catch (x) {}
    busy--;
  }

  function __s1d_stack() {
    var s = '', lim = Error.stackTraceLimit;
    try { Error.stackTraceLimit = 50; } catch (x) {}
    try { throw new Error('s1diag'); } catch (e) { s = String(e.stack || ''); }
    try { Error.stackTraceLimit = lim; } catch (x) {}
    var L = s.split('\n'), res = [], i, ln;
    for (i = 0; i < L.length && res.length < 3; i++) {
      ln = L[i].replace(/^\s+|\s+$/g, '');
      if (!ln || /^Error\b/.test(ln) || ln.indexOf('__s1d_') >= 0 ||
          (SELF_FILE && ln.indexOf(SELF_FILE) >= 0)) continue;
      res.push(ln.replace(/^at\s+/, ''));
    }
    return res.join(' < ') || '(no external frames)';
  }

  // compact rendering of a (possibly partial) descriptor
  function __s1d_rd(d) {
    if (d === undefined || d === null) return 'absent';
    if (typeof d !== 'object' && typeof d !== 'function') return 'invalid(' + typeof d + ')';
    function b(x) { return x === undefined ? '-' : (x ? '1' : '0'); }
    function f(name) { return (name in d) ? (typeof d[name] === 'function' ? 'Y' : 'N(' + typeof d[name] + ')') : '-'; }
    try {
      return '{c' + b(d.configurable) + ' e' + b(d.enumerable) + ' w' + b(d.writable) +
        ' v:' + (('value' in d) ? typeof d.value : '-') + ' get:' + f('get') + ' set:' + f('set') + '}';
    } catch (x) { return '{unrenderable: ' + x + '}'; }
  }

  function __s1d_sig(d) {     // "looks like the preload accessor"
    return !!d && typeof d.get === 'function' && typeof d.set === 'function' &&
      d.configurable === true && d.enumerable === false;
  }

  function __s1d_st() {
    if (!inner) return 'absent';
    if (oHOP.call(inner, 'value')) return 'data:' + typeof inner.value;
    return 'acc(' + (innerMine ? 'mine' : 'lib') + ')';
  }

  function __s1d_brief(e) { return e ? ('#' + e.i + ' +' + e.t + 'ms ' + e.type + ' ' + e.msg + ' [' + e.st + ']') : null; }

  function __s1d_ev(type, msg, at) {
    var e = { i: ++seq, t: Date.now() - t0, type: type, msg: msg, st: __s1d_st(), at: at || '' };
    if (!first) first = e;
    last = e;
    if (events.length < CAP) events.push(e);
    if (lines < CAP) {
      lines++;
      __s1d_out('[T-s1] +' + e.t + 'ms #' + e.i + ' ' + type + ' ' + msg + ' [' + e.st + ']' + (e.at ? ' @ ' + e.at : ''));
    } else if (lines === CAP) {
      lines++;
      __s1d_out('[T-s1] console cap (' + CAP + ') reached - further events are only counted');
    }
    return e;
  }

  function __s1d_copyH() { var c = {}, k; for (k in h) if (oHOP.call(h, k)) c[k] = h[k]; return c; }

  function __s1d_noteDefine(d, stack) {   // update history flags after a define landed on T
    if (!d) return;
    h.everDef = true;
    innerMine = MINE_HINT ? stack.indexOf(MINE_HINT) >= 0 : __s1d_sig(d);
    if (innerMine) h.mineDefine = true; else h.libDefine = true;
    if (oHOP.call(d, 'value') && typeof d.value === 'function') h.fnDefine = true;
  }

  // ---------------------------------------------------------------- the logging accessor
  function __s1d_isOurs(d) { return !!d && d.get === __s1d_get; }

  function __s1d_get() {
    var d = inner, v;
    if (busy) {
      if (!d) return undefined;
      return oHOP.call(d, 'value') ? d.value : (d.get ? d.get.call(this) : undefined);
    }
    var at = __s1d_stack();
    try {
      v = !d ? undefined : (oHOP.call(d, 'value') ? d.value : (d.get ? d.get.call(this) : undefined));
    } catch (x) {
      n.reads++;
      __s1d_ev('read', 'getter THREW ' + x, at);
      throw x;
    }
    n.reads++;
    var e = __s1d_ev('read', '-> ' + typeof v, at);
    if (v === undefined) {
      n.undefReads++;
      lastBad = { e: __s1d_brief(e), st: e.st, h: __s1d_copyH() };
      if (!firstBad) firstBad = lastBad;
    }
    return v;
  }

  function __s1d_set(v) {
    var d = inner, how;
    if (!d) how = 'nowhere(no inner)';
    else if (oHOP.call(d, 'value')) how = d.writable ? 'data-slot' : 'IGNORED(read-only data)';
    else how = d.set ? 'inner-setter(' + (innerMine ? 'mine' : 'lib') + ')' : 'IGNORED(accessor without setter)';
    if (!busy) {
      n.writes++;
      if (typeof v === 'function') h.fnWrite = true;
      var e = __s1d_ev('write', typeof v + ' via ' + how, __s1d_stack());
      if (lines <= CAP) { busy++; try { ctrace.call(C, '[T-s1] write #' + e.i + ' trace'); } catch (x) {} busy--; }
    }
    if (!d) return;
    if (oHOP.call(d, 'value')) { if (d.writable) d.value = v; }
    else if (d.set) d.set.call(this, v);
  }

  function __s1d_wrap() {
    if (!T || !inner || !inner.configurable) { wrapped = false; return false; }
    oDP(T, KEY, { get: __s1d_get, set: __s1d_set, enumerable: !!inner.enumerable, configurable: true });
    wrapped = true;
    return true;
  }

  function __s1d_unwrap() {
    if (wrapped && T && inner && __s1d_isOurs(oGOPD(T, KEY))) oDP(T, KEY, inner);
    wrapped = false;
  }

  // compare reality with what we believe; detects delete / assignment that bypassed the hooks
  function __s1d_sync(why, at) {
    if (!T) return;
    var d = oGOPD(T, KEY), before;
    if (__s1d_isOurs(d)) return;
    if (!d) {
      if (inner) {
        before = __s1d_st();
        inner = null; innerMine = false; wrapped = false;
        n.deletes++;
        if (h.everDef) h.delAfterDef = true;
        __s1d_ev('delete', before + ' -> absent (seen by ' + why + ')', at);
      }
      return;
    }
    if (!wrapped && inner) { inner = d; return; }   // unwrappable (non-configurable) slot: just refresh
    if (wrapped) {                                    // our wrapper vanished and something else took its place
      n.deletes++;
      if (h.everDef) h.delAfterDef = true;
      __s1d_ev('delete', __s1d_st() + ' -> replaced between polls (inferred, seen by ' + why + ')', at);
    }
    inner = d; innerMine = __s1d_sig(d); wrapped = false;
    n.writes++;
    h.everDef = true;
    if (oHOP.call(d, 'value') && typeof d.value === 'function') h.fnWrite = true;
    __s1d_ev('write', 'appeared outside hooks (plain assignment?) ' + __s1d_rd(d) + ' (seen by ' + why + ')', at);
    __s1d_wrap();
  }

  // ---------------------------------------------------------------- T discovery
  function __s1d_T() {
    if (T) return T;
    if (done) return null;
    var c;
    try { c = G[GLOBAL_NAME]; } catch (x) { return null; }
    if (c !== undefined && c !== null && (typeof c === 'function' || typeof c === 'object')) __s1d_resolve(c);
    return T;
  }

  function __s1d_resolve(t) {
    if (T || done) return;
    T = t; tFound = Date.now();
    if (tPoll) { clearInterval(tPoll); tPoll = null; }
    var d = oGOPD(T, KEY), i, p;
    inner = d || null;
    if (inner) __s1d_noteDefine(inner, '');
    __s1d_ev('T-found', GLOBAL_NAME + ' (' + typeof T + ') found; s1 currently ' + __s1d_rd(d), '');
    for (i = 0; i < pend.length; i++) {
      p = pend[i];
      if (p.o !== T) continue;
      n.otherDefines--; n.descWrites++;
      if (p.fn) h.otherFn--;
      p.e.type = 'define';
      p.e.msg += ' (target later identified as T)';
    }
    pend = [];
    __s1d_wrap();
    dPoll = setInterval(__s1d_poll, DESC_POLL_MS);
    endTimer = setTimeout(function __s1d_end() { __s1d_finish('window elapsed'); }, WINDOW_MS);
  }

  function __s1d_poll() {
    if (Date.now() - tFound > WINDOW_MS) { clearInterval(dPoll); dPoll = null; return; }
    __s1d_sync('50ms poll', '');
  }

  // ---------------------------------------------------------------- define hooks
  function __s1d_defineOnT(api, desc, fwd) {
    var at = __s1d_stack(), r, err = null, threw = false;
    __s1d_sync('pre-' + api, at);
    // put the real descriptor back so partial descriptors merge exactly as without us
    if (wrapped && __s1d_isOurs(oGOPD(T, KEY))) oDP(T, KEY, inner);
    wrapped = false;
    try { r = fwd(); } catch (x) { err = x; threw = true; }
    inner = oGOPD(T, KEY) || null;
    n.descWrites++;
    if (inner) __s1d_noteDefine(inner, at); else innerMine = false;
    var ok = __s1d_wrap();
    __s1d_ev('define', api + ' ' + __s1d_rd(desc) + (threw ? ' THREW ' + err : '') +
      (inner && !ok ? ' (non-configurable: reads/writes no longer observable)' : ''), at);
    if (threw) throw err;
    return r;
  }

  function __s1d_other(api, o, desc) {
    var fn = false;
    try { fn = !!desc && (typeof desc.value === 'function' || typeof desc.get === 'function'); } catch (x) {}
    n.otherDefines++;
    if (fn) h.otherFn++;
    var e = __s1d_ev('define-other', api + ' on ' + (o === null ? 'null' : typeof o) + ' ' + __s1d_rd(desc), __s1d_stack());
    if (!T && pend.length < CAP) pend.push({ o: o, e: e, fn: fn });
  }

  function __s1d_hDP(o, k, d) {
    if (k !== KEY || busy || done) return oDP(o, k, d);
    var t = __s1d_T();
    if (t && o === t) return __s1d_defineOnT('Object.defineProperty', d, function __s1d_f() { return oDP(o, k, d); });
    __s1d_other('Object.defineProperty', o, d);
    return oDP(o, k, d);
  }

  function __s1d_hRDP(o, k, d) {
    if (k !== KEY || busy || done) return rDP(o, k, d);
    var t = __s1d_T();
    if (t && o === t) return __s1d_defineOnT('Reflect.defineProperty', d, function __s1d_f() { return rDP(o, k, d); });
    __s1d_other('Reflect.defineProperty', o, d);
    return rDP(o, k, d);
  }

  function __s1d_hDPs(o, props) {
    var has = false;
    if (!busy && !done && props !== null && (typeof props === 'object' || typeof props === 'function')) {
      try { has = oHOP.call(props, KEY) && OP.propertyIsEnumerable.call(props, KEY); } catch (x) {}
    }
    if (!has) return oDPs(o, props);
    var t = __s1d_T(), d;
    try { d = props[KEY]; } catch (x) {}
    if (t && o === t) return __s1d_defineOnT('Object.defineProperties', d, function __s1d_f() { return oDPs(o, props); });
    __s1d_other('Object.defineProperties', o, d);
    return oDPs(o, props);
  }

  function __s1d_hDG(k, fn) {
    if (k !== KEY || busy || done) return oDG.call(this, k, fn);
    var self = this, t = __s1d_T(), d = { get: fn, enumerable: true, configurable: true };
    if (t && self === t) return __s1d_defineOnT('__defineGetter__', d, function __s1d_f() { return oDG.call(self, k, fn); });
    __s1d_other('__defineGetter__', self, d);
    return oDG.call(self, k, fn);
  }

  function __s1d_hDS(k, fn) {
    if (k !== KEY || busy || done) return oDS.call(this, k, fn);
    var self = this, t = __s1d_T(), d = { set: fn, enumerable: true, configurable: true };
    if (t && self === t) return __s1d_defineOnT('__defineSetter__', d, function __s1d_f() { return oDS.call(self, k, fn); });
    __s1d_other('__defineSetter__', self, d);
    return oDS.call(self, k, fn);
  }

  // ---------------------------------------------------------------- presence hooks
  function __s1d_hHOP(k) {
    var r = oHOP.call(this, k);
    if (k === KEY && !busy && !done) {
      var t = __s1d_T();
      if (t && this === t) { n.presence++; __s1d_ev('has', 'hasOwnProperty -> ' + r, __s1d_stack()); }
    }
    return r;
  }

  function __s1d_hHas(o, k) {
    var r = rHas(o, k);
    if (k === KEY && !busy && !done) {
      var t = __s1d_T();
      if (t && o === t) { n.presence++; __s1d_ev('has', 'Reflect.has -> ' + r, __s1d_stack()); }
    }
    return r;
  }

  // ---------------------------------------------------------------- transparency hooks
  // Report the real descriptor instead of our wrapper, so the library sees what it would without us.
  function __s1d_innerCopy() {
    var d = inner;
    return oHOP.call(d, 'value')
      ? { value: d.value, writable: d.writable, enumerable: d.enumerable, configurable: d.configurable }
      : { get: d.get, set: d.set, enumerable: d.enumerable, configurable: d.configurable };
  }
  function __s1d_hGOPD(o, k) {
    var d = oGOPD(o, k);
    return (k === KEY && T && o === T && wrapped && inner && __s1d_isOurs(d)) ? __s1d_innerCopy() : d;
  }
  function __s1d_hRGOPD(o, k) {
    var d = rGOPD(o, k);
    return (k === KEY && T && o === T && wrapped && inner && __s1d_isOurs(d)) ? __s1d_innerCopy() : d;
  }
  function __s1d_hGOPDs(o) {
    var r = oGOPDs(o);
    if (T && o === T && wrapped && inner && r && __s1d_isOurs(r[KEY])) r[KEY] = __s1d_innerCopy();
    return r;
  }

  // ---------------------------------------------------------------- install / restore
  function __s1d_hook(obj, name, orig, fn) {
    if (!obj || typeof orig !== 'function') return;
    hooks.push([obj, name, orig, fn]);
    obj[name] = fn;
  }

  function __s1d_restore() {
    var i, x;
    for (i = hooks.length - 1; i >= 0; i--) {
      x = hooks[i];
      if (x[0][x[1]] === x[3]) x[0][x[1]] = x[2];
      else __s1d_out('[T-s1] note: ' + x[1] + ' was replaced by the page meanwhile; left as is');
    }
    hooks = [];
  }

  // ---------------------------------------------------------------- verdict
  function __s1d_verdictAt(st, hh) {
    if (st === 'absent') return hh.delAfterDef ? 'deleted-after-definition' : 'never-defined';
    if (st === 'acc(mine)') {
      if (hh.fnWrite) return 'library-assigned-then-lost';
      if (hh.libDefine || hh.otherFn > 0) return 'library-defined-but-shadowed';
      return 'my-getter-returned-undefined';
    }
    if (hh.fnWrite || hh.fnDefine) return 'library-assigned-then-lost';
    if (hh.delAfterDef) return 'deleted-after-definition';
    return 'never-defined';
  }

  var WHY = {
    'my-getter-returned-undefined': 'your preload accessor was live and its getter returned undefined; no function was ever written or defined for s1',
    'library-assigned-then-lost': 'a function was written/defined for s1, yet a later read returned undefined (setter stored it where the getter does not look, or slot was reset)',
    'library-defined-but-shadowed': 'the library defined s1 (on T or another object) but your accessor is what answers reads on T',
    'never-defined': 'no function ever reached T.s1 by define or assignment',
    'deleted-after-definition': 's1 existed, then its descriptor disappeared (delete)'
  };

  function __s1d_finish(reason) {
    if (done) return G.__s1diag.summary;
    done = true;
    if (tPoll) clearInterval(tPoll);
    if (dPoll) clearInterval(dPoll);
    if (endTimer) clearTimeout(endTimer);
    if (T) __s1d_sync('final check', '');
    __s1d_restore();
    if (!KEEP_ACCESSOR) __s1d_unwrap();

    var finalType = 'n/a (' + GLOBAL_NAME + ' never appeared)';
    if (T) {
      busy++;
      try { finalType = typeof T[KEY]; } catch (x) { finalType = 'read threw: ' + x; }
      busy--;
    }

    var verdict, confidence, why;
    if (!T) {
      verdict = 'never-defined'; confidence = 'low';
      why = GLOBAL_NAME + ' never appeared within ' + T_WAIT_MS + 'ms';
    } else if (lastBad) {
      verdict = __s1d_verdictAt(lastBad.st, lastBad.h); confidence = 'high';
      why = WHY[verdict] + ' (judged at last undefined read ' + lastBad.e + ')';
    } else if (finalType === 'undefined') {
      verdict = __s1d_verdictAt(__s1d_st(), h); confidence = 'medium';
      why = WHY[verdict] + ' (no undefined read was observed; judged from final state)';
    } else {
      confidence = 'low';
      verdict = h.delAfterDef ? 'deleted-after-definition'
        : h.fnWrite ? 'library-assigned-then-lost'
        : (h.libDefine && h.mineDefine) || h.otherFn > 0 ? 'library-defined-but-shadowed'
        : h.mineDefine ? 'my-getter-returned-undefined' : 'never-defined';
      why = WHY[verdict] + ' (no undefined read in window and s1 is ' + finalType + ' now; verdict from history only)';
    }

    var summary = {
      ended: reason || 'finish() called',
      tFoundMs: T ? tFound - t0 : null,
      counts: {
        descriptorWrites: n.descWrites, reads: n.reads, writes: n.writes, deletes: n.deletes,
        presenceChecks: n.presence, definesOnOtherObjects: n.otherDefines, undefinedReads: n.undefReads
      },
      firstEvent: __s1d_brief(first),
      lastEvent: __s1d_brief(last),
      firstUndefinedRead: firstBad ? firstBad.e : null,
      finalTypeof: finalType,
      finalState: T ? __s1d_st() : 'n/a',
      accessorKept: !!(KEEP_ACCESSOR && wrapped),
      verdict: verdict,
      confidence: confidence,
      why: why
    };
    G.__s1diag.summary = summary;
    __s1d_out('[T-s1-SUMMARY]', summary);
    return summary;
  }

  // ---------------------------------------------------------------- go
  G.__s1diag = { events: events, summary: null, finish: function () { return __s1d_finish('finish() called'); } };

  __s1d_hook(O, 'defineProperty', oDP, __s1d_hDP);
  __s1d_hook(O, 'defineProperties', oDPs, __s1d_hDPs);
  __s1d_hook(O, 'getOwnPropertyDescriptor', oGOPD, __s1d_hGOPD);
  __s1d_hook(O, 'getOwnPropertyDescriptors', oGOPDs, __s1d_hGOPDs);
  __s1d_hook(OP, 'hasOwnProperty', oHOP, __s1d_hHOP);
  __s1d_hook(OP, '__defineGetter__', oDG, __s1d_hDG);
  __s1d_hook(OP, '__defineSetter__', oDS, __s1d_hDS);
  if (R) {
    __s1d_hook(R, 'defineProperty', rDP, __s1d_hRDP);
    __s1d_hook(R, 'has', rHas, __s1d_hHas);
    __s1d_hook(R, 'getOwnPropertyDescriptor', rGOPD, __s1d_hRGOPD);
  }

  __s1d_out('[T-s1] diagnostic armed, waiting for ' + GLOBAL_NAME);
  __s1d_T();
  if (!T) {
    tPoll = setInterval(function __s1d_tp() {
      if (Date.now() - t0 > T_WAIT_MS) { clearInterval(tPoll); tPoll = null; __s1d_finish(GLOBAL_NAME + ' not found'); return; }
      __s1d_T();
    }, T_POLL_MS);
  }
})();
