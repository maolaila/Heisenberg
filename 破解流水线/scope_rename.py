"""T-14：作用域感知的变量用法分析 + 语义命名。

为什么必须作用域感知（全局正则的坑）：
  全局统计时，`t` 在这些函数里都出现
    function a(t){...}  function b(t){...}  function c(t){...}
  结果每个特征都只有 1 次，完全没法分类。
  实际 `t` 在 a 里可能是数组，在 b 里可能是函数。

设计：
  1. 词法扫描（跳过字符串/正则/注释）-> 得到"干净"的位置映射
  2. 括号配对找 function 体 -> 每个 body 是一个作用域
  3. 每个作用域内单独统计变量用法
  4. 按用法推断语义名（不猜业务名）
  5. 在作用域区间内做安全重命名
"""
from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


# ---------------------------------------------------------------- 词法掩码
class Mask:
    """把字符串/正则/注释的位置标出来，后续正则都在"干净区"上跑。"""

    def __init__(self, src: str):
        self.src = src
        self.n = len(src)
        self.clean = bytearray(b"1" * self.n)   # 1=代码, 0=字符串/正则/注释
        self._build()

    def _build(self):
        src, n = self.src, self.n
        i = 0
        while i < n:
            c = src[i]
            if c == "/" and i + 1 < n and src[i + 1] == "/":
                j = src.find("\n", i)
                j = n if j < 0 else j
                for k in range(i, j):
                    self.clean[k] = 0
                i = j
                continue
            if c == "/" and i + 1 < n and src[i + 1] == "*":
                j = src.find("*/", i)
                j = n if j < 0 else j + 2
                for k in range(i, min(j, n)):
                    self.clean[k] = 0
                i = j
                continue
            if c in "'\"":
                q = c
                j = i + 1
                while j < n:
                    if src[j] == "\\":
                        j += 2
                        continue
                    if src[j] == q:
                        j += 1
                        break
                    if src[j] in "\r\n":
                        break
                    j += 1
                for k in range(i, min(j, n)):
                    self.clean[k] = 0
                i = j
                continue
            if c == "/":
                # 正则判定：前一个非空白 clean 字符
                k = i - 1
                while k >= 0 and (self.clean[k] == 0 or src[k] in " \t\r\n"):
                    k -= 1
                prev = src[k] if k >= 0 else ""
                if prev in "" or prev in "(,=:[!&|?{};+-*%~^<>":
                    j = i + 1
                    incls = False
                    while j < n:
                        ch = src[j]
                        if ch == "\\":
                            j += 2
                            continue
                        if ch == "[":
                            incls = True
                        elif ch == "]":
                            incls = False
                        elif ch == "/" and not incls:
                            j += 1
                            while j < n and src[j].isalpha():
                                j += 1
                            break
                        elif ch in "\r\n":
                            break
                        j += 1
                    for k2 in range(i, min(j, n)):
                        self.clean[k2] = 0
                    i = j
                    continue
            i += 1

    def at(self, i: int) -> bool:
        return 0 <= i < self.n and self.clean[i] == 1

    def code_only(self) -> str:
        """把非代码区替换成空格，长度不变（位置仍可对齐）。"""
        return "".join(self.src[i] if self.clean[i] else " "
                       for i in range(self.n))


def match_brace(clean: str, open_pos: int) -> int:
    depth = 0
    for i in range(open_pos, len(clean)):
        c = clean[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1


# ---------------------------------------------------------------- 作用域
@dataclass
class Scope:
    start: int          # '{' 位置
    end: int            # '}' 位置
    params: list[str]
    func_start: int
    vars: set[str] = field(default_factory=set)

    @property
    def body_start(self) -> int:
        return self.start + 1


FUNC_RE = re.compile(
    r"\bfunction\s*([A-Za-z_$][\w$]*)?\s*\(([^)]{0,300})\)\s*\{"
)


def find_scopes(src: str, clean: str) -> list[Scope]:
    out = []
    for m in FUNC_RE.finditer(clean):
        ob = m.end() - 1
        cb = match_brace(clean, ob)
        if cb < 0:
            continue
        params = [x.strip() for x in m.group(2).split(",") if x.strip()]
        params = [p for p in params if re.fullmatch(r"[A-Za-z_$][\w$]*", p)]
        out.append(Scope(start=ob, end=cb, params=params, func_start=m.start()))
    # 箭头函数 `(a,b)=>{` 与 `x=>{`
    for m in re.finditer(r"\(([^()]{0,120})\)\s*=>\s*\{", clean):
        ob = m.end() - 1
        cb = match_brace(clean, ob)
        if cb < 0:
            continue
        params = [x.strip() for x in m.group(1).split(",") if x.strip()]
        params = [p for p in params if re.fullmatch(r"[A-Za-z_$][\w$]*", p)]
        out.append(Scope(start=ob, end=cb, params=params, func_start=m.start()))
    for m in re.finditer(r"\b([A-Za-z_$][\w$]*)\s*=>\s*\{", clean):
        ob = m.end() - 1
        cb = match_brace(clean, ob)
        if cb < 0:
            continue
        out.append(Scope(start=ob, end=cb, params=[m.group(1)],
                         func_start=m.start()))
    out.sort(key=lambda s: (s.start, -s.end))
    return out


# ---------------------------------------------------------------- 用法特征
USAGE_PATTERNS = {
    # (名字, 正则模板, 权重)
    "is_loop_counter": (r"\bfor\s*\(\s*(?:var\s+)?{n}\s*=\s*0\s*;", 5),
    "loop_bound":      (r"\b{n}\s*<\s*[^;{]{0,40};\s*{n}\+", 4),
    "len_read":        (r"\b{n}\.length\b", 4),
    "len_source":      (r"=\s*{n}\.length\s*;", 5),
    "push":            (r"\b{n}\.push\s*\(", 5),
    "join":            (r"\b{n}\.join\s*\(", 4),
    "concat_arr":      (r"\b{n}\.concat\s*\(", 4),
    "index_get":       (r"\b{n}\[", 2),
    "index_get_str":   (r"\b{n}\[\s*(?:[A-Za-z_$][\w$]*|\d+)\s*\]", 2),
    "ctor_new":        (r"new\s+{n}\s*\(", 5),
    "called":          (r"\b{n}\s*\(", 3),
    "call_apply":      (r"\b{n}\.(?:call|apply|bind)\s*\(", 5),
    "proto":           (r"\b{n}\.prototype\b", 5),
    "str_append":      (r"\b{n}\s*\+=\s*[\"']", 5),
    "plus_eq":         (r"\b{n}\s*\+=", 2),
    "typeof_chk":      (r"typeof\s+{n}\b", 3),
    "assigned_str":    (r"\b{n}\s*=\s*[\"']", 3),
    "assigned_new":    (r"\b{n}\s*=\s*new\s+", 3),
    "obj_prop_use":    (r"\b{n}\.[A-Za-z_$][\w$]*\s*[=(]", 2),
    "in_cond":         (r"if\s*\(\s*{n}\b", 2),
    "not_operand":     (r"!\s*{n}\b", 2),
    "eq_null":         (r"\b{n}\s*===?\s*null|\b{n}\s*!==?\s*null", 2),
    "returned":        (r"return\s+{n}\s*[;)}]", 3),
    "increment":       (r"\+\+\s*{n}\b|\b{n}\+\+", 3),
}

# 语义名候选（按特征优先级）
RULES = [
    # (必须有的特征, 名称, 说明)
    (("is_loop_counter",),            "idx",   "循环计数"),
    (("len_source",),                 "len",   "从 .length 取值"),
    (("proto",),                      "Cls",   "有 prototype"),
    (("ctor_new",),                   "Cls",   "被 new 调用"),
    (("call_apply",),                 "fn",    "有 call/apply/bind"),
    (("push",),                       "list",  "有 push"),
    (("join",),                       "list",  "有 join"),
    (("str_append",),                 "str",   "字符串累加"),
    (("len_read",),                   "arr",   "读 .length"),
    (("index_get",),                  "arr",   "被索引"),
    (("called",),                     "fn",    "被调用"),
    (("plus_eq",),                    "acc",   "累加"),
    (("obj_prop_use",),               "obj",   "属性访问"),
    (("typeof_chk",),                 "val",   "typeof 检查"),
    (("assigned_str",),               "str",   "赋字符串"),
    (("assigned_new",),               "inst",  "赋 new 对象"),
    (("increment",),                  "num",   "自增"),
    (("in_cond",),                    "cond",  "条件判断"),
]


def collect_usage(scope_text: str, clean_scope: str, names: set[str]) -> dict:
    usage: dict[str, Counter] = {}
    for nm in names:
        c = Counter()
        for key, (tmpl, w) in USAGE_PATTERNS.items():
            pat = tmpl.replace("{n}", re.escape(nm))
            hits = len(re.findall(pat, clean_scope))
            if hits:
                c[key] = hits * w if w > 1 else hits
        if c:
            usage[nm] = c
    return usage


def infer_name(usage: Counter) -> tuple[str, str]:
    keys = set(usage)
    for need, name, why in RULES:
        if all(k in keys for k in need):
            return name, why
    return "", ""


def main() -> int:
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"C:\Heisenberg\破解流水线\re_out\index.2676d.s3.js")
    src = p.read_text(encoding="utf-8", errors="replace")
    print(f"{p.name}  {len(src):,}")

    mask = Mask(src)
    clean = mask.code_only()
    scopes = find_scopes(src, clean)
    print(f"作用域 {len(scopes)} 个")

    # 只看"单字母/短名"的变量（混淆产物），跳过业务名
    SHORT = re.compile(r"^[A-Za-z_$][\w$]{0,2}$")

    stat = Counter()
    samples = defaultdict(list)
    total_rename = 0
    plan = []

    for sc in scopes:
        body = clean[sc.body_start:sc.end]
        if not body:
            continue
        # 作用域内声明的局部变量
        locals_ = set(sc.params)
        for m in re.finditer(r"\b(?:var|let|const)\s+([^;]{1,300})", body):
            for part in m.group(1).split(","):
                nm = re.match(r"\s*([A-Za-z_$][\w$]*)", part)
                if nm:
                    locals_.add(nm.group(1))
        # 只要短名（混淆名）
        cands = {x for x in locals_ if SHORT.match(x) and x not in
                 ("var", "let", "const", "new", "if", "for", "in", "of",
                  "do", "try", "return", "this", "null", "true", "false")}
        if not cands:
            continue
        usage = collect_usage(src[sc.body_start:sc.end], body, cands)
        for nm, u in usage.items():
            name, why = infer_name(u)
            if not name:
                continue
            total_rename += 1
            stat[name] += 1
            if len(samples[name]) < 4:
                samples[name].append((nm, why, dict(u.most_common(3))))
            plan.append({
                "scope": [sc.body_start, sc.end],
                "var": nm, "to": name, "why": why,
                "top_feat": dict(u.most_common(3)),
            })

    print(f"\n可命名变量 {total_rename} 个")
    print("\n=== 语义名分布")
    for name, n in stat.most_common():
        print(f"  {name:6} {n:>5}   {samples[name][0][1] if samples[name] else ''}")
        for nm, why, feat in samples[name][:2]:
            print(f"          e.g. {nm!r} -> {name}  {feat}")

    out = Path(__file__).resolve().parent / "rename_plan.json"
    out.write_text(__import__("json").dumps(plan, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"\n-> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
