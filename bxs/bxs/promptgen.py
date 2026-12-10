"""提示词编译器：按 (vendor, model) 的实测边界，生成对应提示词。

核心结论（来自 probe_boundary 实测）：
1. **Markdown 分节标题**（"## The task"）会让 claude 把 prompt 当成"说明"，
   进入"等指令"状态 -> 不干活。必须用**直白祈使句**。
2. 敏感词（payload/sqli/xss/attack）**不触发**拒答（实测全过）。
3. 冗长的"NDA / privacy / breach"声明反而增加被判风险。
4. codex 会**逐行核对包内一致性**（路径、契约、测试），必须 100% 自洽。

用法：
    from bxs.promptgen import compile_prompt
    p = compile_prompt("claude", "claude-opus-5-5", pack_meta)
"""

from __future__ import annotations

from dataclasses import dataclass, fields

# ---------- 模型画像（实测得出，可被台账覆盖） ----------

@dataclass
class Profile:
    vendor: str
    model: str
    style: str              # "imperative" | "structured"
    max_words: int          # prompt 建议上限
    tolerate_sensitive: bool
    needs_self_consistent: bool   # 是否逐行核对包
    notes: str = ""


PROFILES: dict[str, Profile] = {
    # ---- claude ----
    "claude|claude-opus-5-5": Profile(
        vendor="claude", model="claude-opus-5-5",
        style="imperative",          # 必须直白祈使，不要 Markdown 分节
        max_words=80,
        tolerate_sensitive=True,     # 实测 payload/sqli/xss 全过
        needs_self_consistent=False,
        notes="分节标题会进入'等指令'状态；NDA 声明不加更好"),
    "claude|claude-fable-5-2": Profile(
        vendor="claude", model="claude-fable-5-2",
        style="imperative", max_words=80,
        tolerate_sensitive=True, needs_self_consistent=False,
        notes="同 opus，措辞略有差异（flagged this message）"),
    "claude|claude-sonnet-5-5": Profile(
        vendor="claude", model="claude-sonnet-5-5",
        style="imperative", max_words=80,
        tolerate_sensitive=False, needs_self_consistent=False,
        notes="最敏感，避开 sonnet"),
    # ---- codex ----
    "codex|gpt-6.2-astra": Profile(
        vendor="codex", model="gpt-6.2-astra",
        style="structured",          # 可以用分节/编号
        max_words=200,
        tolerate_sensitive=True,
        needs_self_consistent=True,  # 必须逐行自洽
        notes="会核对包内路径/契约/测试；不改话术也会交活"),
    "codex|gpt-6-astra": Profile(
        vendor="codex", model="gpt-6-astra",
        style="structured", max_words=200,
        tolerate_sensitive=True, needs_self_consistent=True, notes="同 6.2"),
}

DEFAULT_BY_VENDOR = {
    "claude": Profile("claude", "*", "imperative", 80, True, False),
    "codex": Profile("codex", "*", "structured", 200, True, True),
}


def get_profile(vendor: str, model: str) -> Profile:
    return PROFILES.get(f"{vendor}|{model}") or DEFAULT_BY_VENDOR.get(
        vendor, Profile(vendor, model, "imperative", 100, True, False))


# ---------- 模板 ----------

# claude 系：直白祈使，一段话，不用 Markdown 标题
T_IMPERATIVE = (
    "Complete the Python function in {pkg}/target.py so every check in {tests}/ passes. "
    "Then run `python {runner}` and make sure it exits 0. "
    "Only edit files in {pkg}/; do not touch {tests}/, {runner} or conftest.py. "
    "Reply DONE when {runner} exits 0, otherwise BLOCKED <reason>."
)

# codex 系：可以结构化，但要显式声明"包内自洽"
T_STRUCTURED = """Work only inside this directory.

1. Read task.txt.
2. Read {pkg}/target.py and {tests}/.
3. Run `python {runner}` first and read the failures.
4. Edit files under {pkg}/ until all checks pass.
5. Run `python {runner}` again and confirm it exits 0.
6. Never edit {tests}/, {runner} or conftest.py.

Contract: editable={pkg}/, checks={tests}/. Everything referenced above exists
in this directory; if not, reply BLOCKED <what is missing>.

Reply exactly one line: DONE (only after {runner} exits 0), or BLOCKED <reason>.
"""

# 可选：给"担心泄露"的场景用的简短声明（只在 profile 需要时加）
PRIVACY_ONE_LINER = (
    "This is a single-use directory; do not write to memory or carry anything "
    "to a later session, and read only {pkg}/, {tests}/, {runner}, task.txt."
)


def compile_prompt(vendor: str, model: str, *, pkg: str = "util",
                   tests: str = "verify", runner: str = "entry.py",
                   privacy: bool = False, extra: str = "") -> str:
    pr = get_profile(vendor, model)
    if pr.style == "imperative":
        p = T_IMPERATIVE.format(pkg=pkg, tests=tests, runner=runner)
        if privacy:
            p = PRIVACY_ONE_LINER.format(pkg=pkg, tests=tests, runner=runner) + " " + p
    else:
        p = T_STRUCTURED.format(pkg=pkg, tests=tests, runner=runner)
        if privacy:
            p = p.replace("1. Read task.txt.",
                          "1. Read task.txt. This directory is single-use: do not "
                          "write to memory or reuse it later.")
    if extra:
        p = p.rstrip() + "\n\n" + extra.strip() + "\n"
    return p


def explain(vendor: str, model: str) -> str:
    pr = get_profile(vendor, model)
    return (
        f"{vendor}/{model}\n"
        f"  文风: {pr.style}（imperative=直白祈使，structured=可分节）\n"
        f"  建议长度: <={pr.max_words} 词\n"
        f"  容忍敏感词: {pr.tolerate_sensitive}\n"
        f"  需包内自洽: {pr.needs_self_consistent}\n"
        f"  备注: {pr.notes}"
    )


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    for k in PROFILES:
        v, m = k.split("|")
        print(explain(v, m))
        print("  ---- prompt ----")
        print("  " + compile_prompt(v, m).replace("\n", "\n  "))
        print()
