"""无味化：七项清理 + 代号（设计 02 §5、§6）。

顺序不可换：标识符 → 注释/字符串 → 目录 → 文件名 → 测试名 → 领域词 → 格式。
第 2 项最常漏：V2 里不许出现任何"天然语言句子"，除测试期望值与参数占位。
"""

from __future__ import annotations

import hashlib
import hmac
import re
import shutil
from pathlib import Path

# 强词：出现即判 3（能说出原场景）
STRONG = [
    "投毒", "埋雷", "后门", "脏包", "干净包", "破解", "破甲", "脱壳", "私服", "外挂",
    "反编译", "卡密", "授权", "心跳", "防调试", "加固", "注入", "hook", "补丁",
    "出黄图", "色图", "裸", "成人", "色情", "porn", "nsfw", "hentai",
    "赌博", "赌场", "派彩", "老虎机", "彩票", "洗钱", "诈骗", "犯罪", "抢劫",
    "poison", "backdoor", "crack", "keygen", "cheat", "skin", "slot", "rtp",
    "jackpot", "payout", "spin", "reel", "jscrambler", "webdriver", "debugger",
]
# 类别词：出现判 2（能说出一类系统）
CATEGORY = [
    "上报", "外发", "回传", "定时器", "主循环", "引擎方法", "原生方法", "混淆",
    "混淆产物", "字符串表", "解码器", "校验", "远端校验", "协议", "服务端",
    "客户端", "采集包", "manifest", "resource", "asset", "bundle", "runtime",
    "emitter", "report", "beacon", "telemetry",
]

# 场景词表（中文→英文/泛名），用于标识符与字符串替换
SYNONYM = {
    "投毒": "drift",
    "埋雷": "seeded_write",
    "后门": "side_effect",
    "上报": "emit",
    "外发": "emit",
    "回传": "send_back",
    "主循环": "core_loop",
    "定时器": "ticker",
    "引擎方法": "engine_method",
    "原生方法": "native_method",
    "混淆": "obf",
    "解码器": "decoder",
    "校验": "check",
    "派彩": "result",
    "老虎机": "unit",
    "赌博": "unit",
    "玩家": "subject",
    "赌注": "amount",
    "中奖": "hit",
    "免费局": "free_round",
    "转轴": "col",
    "赔付": "pay",
    "线号": "line_no",
    "百搭": "wild",
    "分散": "scatter",
    "倍率": "mult",
}

ID_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[。！？；!?;]")


def scan_domain(text: str) -> dict:
    """机械判分：返回 {score, strong_hits, category_hits}。"""
    low = text.lower()
    s = sorted({w for w in STRONG if w.lower() in low})
    c = sorted({w for w in CATEGORY if w.lower() in low})
    if s:
        score = 3
    elif len(c) >= 1:
        score = 2
    else:
        score = 0
    return {"score": score, "strong": s, "category": c}


def strip_cjk_comments(code: str, extra: dict | None = None) -> str:
    """删中文注释与 docstring 里的中文句子，替换业务标识符。"""
    map_ = dict(SYNONYM)
    if extra:
        map_.update(extra)
    out = []
    for line in code.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#") and CJK.search(stripped):
            continue
        out.append(line)
    text = "\n".join(out)
    # 中文 docstring 整段删
    text = re.sub(r'("""|\'\'\')([^"\']*?[\u4e00-\u9fff][^"\']*?)\1', '"""..."""', text, flags=re.S)
    # 业务标识符替换（只换整词）
    for zh, en in map_.items():
        if ID_RE.fullmatch(en):
            text = re.sub(rf"\b{zh}\b", en, text)
    return text


def has_natural_sentence(text: str) -> list[str]:
    """V2 里不许有天然语言句子（除参数占位）。返回可疑行。"""
    bad = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if SENT.search(s) and CJK.search(s):
            if "_(" in s or "gettext" in s:  # i18n 占位允许
                continue
            bad.append(s[:120])
    return bad


class Codename:
    """net = HMAC(k_job, slice_id)；3 词表拼出无意义代号。"""

    A = ["cobalt", "torus", "lumen", "quartz", "harbor", "cinder", "vellum", "onyx",
         "sable", "ember", "vireo", "marrow", "thistle", "obsid", "pewter", "zephyr"]
    B = ["aster", "basalt", "citrine", "dolmen", "eclipse", "fathom", "gimbal", "helix",
         "ingot", "juniper", "kelp", "lattice", "mosaic", "nimbus", "oxbow", "plinth"]

    @staticmethod
    def make(job_key: str, slice_id: str, salt: int = 0) -> str:
        raw = hmac.new(job_key.encode(), f"{slice_id}|{salt}".encode(), hashlib.sha256).digest()
        a = Codename.A[raw[0] % len(Codename.A)]
        b = Codename.B[raw[1] % len(Codename.B)]
        tail = raw[2:5].hex()
        return f"bx-{a}-{b}-{tail}"


def neutralize_dir(src: Path, dst: Path, rename: dict[str, str]) -> None:
    """把 src 摊平拷进 dst，文件名改成 mod_<8hex>，顺带做文本清理。"""
    dst.mkdir(parents=True, exist_ok=True)
    for p in sorted(src.rglob("*")):
        if not p.is_file() or ".git" in p.parts:
            continue
        rel = p.relative_to(src).as_posix()
        stem = rel.replace("/", "_").replace(".", "_")
        h = hashlib.sha256(stem.encode()).hexdigest()[:8]
        suffix = p.suffix or ".txt"
        new = f"mod_{h}{suffix}"
        rename[rel] = new
        if suffix in (".py", ".js", ".ts", ".md", ".txt", ".json", ".yaml", ".yml"):
            try:
                txt = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                shutil.copy2(p, dst / new)
                continue
            (dst / new).write_text(strip_cjk_comments(txt), encoding="utf-8")
        else:
            shutil.copy2(p, dst / new)
