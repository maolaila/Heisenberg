"""从 returns/ 恢复 base/（避免因 reset 丢掉已花的云端产出）。

规则：每个 slice 取"最新的、vendor 与 codename 匹配"的 return，
按 slice.yaml 的 pack.map 反查真实路径写回 base。
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "bxs"))


def restore(job: Path) -> int:
    n = 0
    for sf in sorted((job / "slices").glob("*/slice.yaml")):
        d = yaml.safe_load(sf.read_text(encoding="utf-8"))
        sid = d["id"]
        cn = (d.get("pack") or {}).get("codename")
        mapping = (d.get("pack") or {}).get("map") or {}
        if not cn:
            print(f"  {sid}: 无 codename（未打包）")
            continue
        cands = sorted((job / "returns").glob(f"*-{cn}.json"))
        if not cands:
            print(f"  {sid}: 无返回")
            continue
        # 取最新的
        rp = max(cands, key=lambda p: p.stat().st_mtime)
        import json

        data = json.loads(rp.read_text(encoding="utf-8-sig"))
        for pack_rel, content in data.items():
            bare = pack_rel[len("pkg/"):] if pack_rel.startswith("pkg/") else pack_rel
            true_rel = mapping.get(bare) or mapping.get(pack_rel)
            if not true_rel:
                print(f"  {sid}: {pack_rel} 不在 map")
                continue
            dst = job / true_rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(content, encoding="utf-8")
            n += 1
            print(f"  {sid} <- {rp.name}  ({true_rel})")
    return n


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        print(f"== {arg}")
        print("restored", restore(Path(arg)), "files")
