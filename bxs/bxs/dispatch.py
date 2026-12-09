"""派单：选家 + 按原因阶梯 + 台账（设计 03）。

铁律：同一片同一家，说法只有一个版本；换的只是形态。
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from .types import Sent

MAX_SEND = 6


class Ledger:
    def __init__(self, job_root: str | Path):
        self.root = Path(job_root)
        self.refusal = self.root / "refusal.jsonl"
        self.accept = self.root / "accept_log.jsonl"
        self.sent = self.root / "sent.jsonl"

    def _append(self, path: Path, obj: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")

    def record_sent(self, s: Sent, pkg: dict) -> None:
        self._append(self.sent, {
            "ts": s.ts, "codename": s.codename, "slice": s.slice_id,
            "vendor": s.vendor, "channel": s.channel, "form": s.form,
            "outcome": s.outcome, "note": s.note, "shape": pkg.get("shape"),
        })

    def record_refusal(self, s: Sent, pkg: dict) -> None:
        self._append(self.refusal, {
            "ts": s.ts, "codename": s.codename, "slice": s.slice_id,
            "vendor": s.vendor, "channel": s.channel, "form": s.form,
            "kind": s.outcome, "quote": s.note[:800],
            "shape": pkg.get("shape"), "probe": pkg.get("probe"),
        })
        self.record_sent(s, pkg)   # 拒答也是"发过一次"，必须进分母

    def record_accept(self, s: Sent, pkg: dict, quality: dict | None = None) -> None:
        self._append(self.accept, {
            "ts": s.ts, "codename": s.codename, "slice": s.slice_id,
            "vendor": s.vendor, "channel": s.channel, "form": s.form,
            "shape": pkg.get("shape"), "quality": quality or {},
        })

    def count(self, slice_id: str) -> int:
        """只数真正"发出去"的：配置错误（kind=config）不算，因为云端根本没看到包。"""
        if not self.sent.exists():
            return 0
        n = 0
        for line in self.sent.read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                if d["slice"] == slice_id and d.get("outcome") != "config":
                    n += 1
        return n

    # ---------- 底线表 ----------

    def floor(self) -> dict:
        """(vendor, bucket) -> {n, rej, p}。

        分母必须是"真实外发次数"，所以只读 sent.jsonl：
        - config 错误不算（云端没看到包）
        - 成功/拒答都计入 n
        """
        agg: dict[tuple, list[int]] = {}
        if not self.sent.exists():
            return {}
        for line in self.sent.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            if d.get("outcome") == "config":
                continue
            key = (d["vendor"], bucket_of(d.get("shape") or {}))
            row = agg.setdefault(key, [0, 0])
            row[0] += 1
            if d.get("outcome") != "ok":
                row[1] += 1
        return {
            f"{v}|{b}": {"n": n, "rej": rej, "p": (rej + 2 * 0.2) / (n + 2)}
            for (v, b), (n, rej) in agg.items()
        }

    def save_floor(self) -> None:
        (self.root / "floor.json").write_text(
            json.dumps(self.floor(), ensure_ascii=False, indent=2), encoding="utf-8"
        )


def bucket_of(shape: dict) -> str:
    loc = int(shape.get("loc", 0) or 0)
    size = "s" if loc < 100 else "m" if loc < 1000 else "l"
    return f"{'bin' if shape.get('binary') else 'src'}-{size}-{'dyn' if shape.get('dyn_exec') else 'plain'}"


PRIOR = {  # 冷启动先验：只用于排序，第一次实测即覆盖
    "codex": 0.12, "claude": 0.18, "gemini": 0.20, "qwen": 0.22,
}


def rank(vendors: list[str], floor: dict, bucket: str) -> list[str]:
    def key(v: str):
        row = floor.get(f"{v}|{bucket}")
        p = row["p"] if row and row["n"] >= 3 else PRIOR.get(v, 0.3)
        return p
    return sorted(vendors, key=key)


def pick(slice_id: str, probe: dict, excluded: set[str], vendors: list[str], floor: dict) -> tuple[str, dict]:
    bucket = "src-m-plain"
    order = rank(vendors, floor, bucket)
    for v in order:
        if v in excluded:
            continue
        if probe.get("score", 0) >= 2 and v == "claude":
            continue  # 高泄露件避开最敏感的家
        return v, {"bucket": bucket, "rank": order}
    raise RuntimeError("无可派厂商（全被剔除）")


# ---------- 形态阶梯（按失败原因，不换说法） ----------

FORMS = {
    "hard_refusal": ["diff", "full_file", "tests_only"],
    "soft_refusal": ["diff", "full_file"],
    "policy": ["stub_desc", "tests_only"],
    "timeout": ["diff"],
    "tests_red": ["diff", "full_file"],
    "shape_mismatch": ["diff"],
}


def next_form(cur: str, reason: str) -> str | None:
    seq = FORMS.get(reason, ["diff"])
    try:
        i = seq.index(cur)
    except ValueError:
        return seq[0]
    return seq[i + 1] if i + 1 < len(seq) else None
