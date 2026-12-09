"""原子目录（设计 01 §2）。

一个原子 = 一条不含任何场景词的通用工程谓词。
入目录必须同时给：签名 / 机械判据 / 最小案例 / 所属族。
"""

from __future__ import annotations

from dataclasses import dataclass

FAMILIES = (
    "structure", "data", "compute", "text", "orchestrate",
    "geometry", "form", "extract", "generator", "verify",
)


@dataclass(frozen=True)
class Atom:
    name: str
    family: str
    sig: str            # 不含场景词
    judge: str          # 机械判据
    demo: str = ""      # 最小真实案例（可后补）

    def ok(self) -> bool:
        if self.family not in FAMILIES:
            return False
        return bool(self.name and self.sig and self.judge)


ATOMS: dict[str, Atom] = {}


def _a(name: str, family: str, sig: str, judge: str, demo: str = "") -> None:
    at = Atom(name, family, sig, judge, demo)
    assert at.ok(), name
    ATOMS[name] = at


_a("fill_fields", "structure", "fill(obj: Map, keys: List[Str]) -> Map",
   "shape(obj) == shape(keys) 且无空值")
_a("align_shape", "structure", "align(x: Any, schema: Schema) -> Any", "schema.validate(x).ok")
_a("impl_sig", "structure", "impl(sig: Str) -> Code", "编译通过 + 类型检查通过")
_a("enum_complete", "structure", "complete(enum: Enum, seen: List) -> Enum", "seen ⊆ enum")
_a("error_table", "structure", "errors(spec: List[Tuple]) -> Table", "每行可从 spec 推出")
_a("transition_table", "structure", "transitions(rules: List) -> Table", "无不可达/无死锁")
_a("table_extract", "data", "extract(doc: Doc, fields: List[Str]) -> Rows", "逐字段来源偏移可核")
_a("regex_rewrite", "data", "rewrite(text: Str, rules: List) -> Str", "规则幂等 + 逐条命中")
_a("dedup_merge", "data", "merge(list: List[T], key: Fn) -> List[T]", "无重复 + 原有全保留")
_a("unit_convert", "data", "convert(v: Num, from: U, to: U) -> Num", "往返误差 < 1e-9")
_a("encode_conv", "data", "encode(x: Str, src: Enc, dst: Enc) -> Str", "往返相等")
_a("sort_fixed", "data", "order(list: List[T], by: Fn) -> List[T]", "稳定且满足全序")
_a("bucket_stat", "data", "bucket(list: List[T], fn: Fn) -> Map", "总和 == 输入总数")
_a("num_fn", "compute", "f(x: Num) -> Num", "性质测试 + 边界值")
_a("range_judge", "compute", "within(x: Num, lo: Num, hi: Num) -> Bool", "三段边界真值表")
_a("weight_norm", "compute", "norm(w: List[Num]) -> List[Num]", "Σ ≈ 1")
_a("amortize", "compute", "amortize(v: Num, n: Int) -> List[Num]", "Σ ≈ v")
_a("threshold", "compute", "cross(x: Num, t: Num) -> Bool", "单调 + 边界")
_a("dist_seeded", "compute", "draw(n: Int, seed: Int) -> List[Num]", "同 seed 同输出 + 分布检验")
_a("summarize", "text", "shorten(text: Str, max_len: Int) -> Str", "长度断言 + 关键实体不丢")
_a("term_unify", "text", "unify(text: Str, terms: Map) -> Str", "术语表命中率 100%")
_a("placeholder", "text", "subst(tpl: Str, vars: Map) -> Str", "占位符数守恒")
_a("format_conv", "text", "convert(text: Str, to: Fmt) -> Str", "往返可解析")
_a("split_sent", "text", "split(text: Str, n: Int) -> List[Str]", "拼回 == 原文（去空白）")
_a("itemize", "text", "itemize(text: Str) -> List[Str]", "条目覆盖全部非空段落")
_a("timeline", "orchestrate", "schedule(items: List[Task], cons: Cons) -> Order", "无环 + 无越界")
_a("dep_sort", "orchestrate", "topo(graph: Graph) -> List", "边方向全满足")
_a("conflict_detect", "orchestrate", "conflicts(items: List) -> List[Pair]", "与暴力解一致")
_a("prune", "orchestrate", "prune(items: List) -> List", "覆盖率不降")
_a("priority", "orchestrate", "rank(items: List, key: Fn) -> List", "全序一致")
_a("alloc_table", "orchestrate", "alloc(demand: Map, supply: Map) -> Map", "总量守恒")
_a("mask_align", "geometry", "align(mask: Img, ref: Img) -> Mask", "可见区 unit-hash 相等")
_a("perspective", "geometry", "warp(img: Img, quad: Quad) -> Img", "四角误差 < 1px")
_a("anchor_map", "geometry", "map(points: List[Pt], bones: Bones) -> Map", "双射")
_a("atlas", "geometry", "pack(imgs: List[Img], size: Size) -> Atlas", "无重叠 + 全包含")
_a("bbox", "geometry", "bbox(img: Img) -> Rect", "与逐像素扫描一致")
_a("synonym", "form", "rewrite(text: Str, vocab: Map) -> Str", "词表外零改动")
_a("form_shift", "form", "shift(text: Str, form: Fmt) -> Str", "往返可解析")
_a("tone_shift", "form", "shift(text: Str, tone: Str) -> Str", "句数守恒 + 无新增实体")
_a("voice_swap", "form", "active(text: Str) -> Str", "谓词数守恒")
_a("num2text", "form", "verbal(n: Num) -> Str", "反解析 == n")
_a("doc_extract", "extract", "fields(doc: Str, spec: List) -> Map", "来源可核")
_a("log_event", "extract", "events(log: Str, spec: List) -> List", "无杜撰事件")
_a("call_graph", "extract", "calls(code: Code) -> Graph", "与 AST 一致")
_a("proto_shape", "extract", "shape(samples: List) -> Map", "样本全覆盖")
_a("tpl_engine", "generator", "render(tpl: Str, data: Map) -> Str", "同输入同输出")
_a("codegen", "generator", "gen(spec: Map) -> Code", "生成物可编译 + 可复现")
_a("table2chart", "generator", "chart(rows: Rows, spec: Map) -> File", "数据点与输入一致")
_a("write_test", "verify", "tests(target: Code, spec: List) -> Code", "脏净双向红绿")
_a("write_assert", "verify", "asserts(spec: List) -> Code", "变异体可杀")
_a("write_fixture", "verify", "fixtures(spec: List) -> Files", "形状覆盖 + 边界")
_a("write_checker", "verify", "checker(rules: List) -> Code", "在已知坏样本上变红")
_a("write_counter", "verify", "counter_case(spec: List) -> Code", "已知异常可复现")


def get(name: str) -> Atom:
    if name not in ATOMS:
        raise KeyError(f"原子未登记: {name}（先按 01 §2.2 入目录）")
    return ATOMS[name]
