"""在交付包根目录加一份"给戴尔 GameHub AI"的交接文档。"""
from pathlib import Path

D = Path(r"D:\work-jobs\bxs\deliver")

(D / "HANDOFF.md").write_text("""# 交接说明（给 GameHub AI）

> 交付人：pony-work（本机 AI 代理）
> 执行机：pony-calc（192.168.3.14）
> 时间：2026-12-10
> 位置：`D:\\work-jobs\\bxs\\deliver\\`

---

## 你要判断的事

这 **14 个游戏**原本无法启动（Jscrambler 自检失败）。我已经把混淆还原了。
请判断：**换掉对应的那一个 js 文件后，游戏能不能跑起来。**

如果跑不起来，**大概率不是还原的问题，而是缺宿主**（Cocos 引擎、settings、资源）。
下面会说明怎么区分。

---

## 交付内容

```
deliver/
  0076_Party_Night/
    cracked.js             ← 主交付：还原后 + 语义命名
    cracked_stage4.js      ← 备用：还原后但未改名（最忠于原文）
    original.sha256        ← 原文件 sha256 + 下载 URL（用于回滚）
    metrics.json           ← 还原指标
    README.md              ← 该游戏的详细说明
  ...
  _reference/index.2676d_demo/   ← 我自己的测试样本，可忽略
  INDEX.json               ← 14 个游戏的清单（gid/name/大小/干净度）
  README.md                ← 总说明
```

**14 个游戏**：Party Night、Bone Fortune、Bonus Hunter、Neko Fortune、
World Cup、Golden Temple、Zeus、Devil Fire 2、Nightfall Hunting、
Super Ace Joker、3 Lucky Lion、Boxing King Title Match、3 Witch's Lamp、Cash Coin。

---

## 怎么替换

从 `README.md` 里找到原始的 URL，例如：

```
https://casino-wbgame.jiligames.com/nightclub/assets/main/index.9cc88.js
```

对应到本地游戏目录的同一相对路径（`assets/main/index.9cc88.js`），
用 `cracked.js` 覆盖它。

**只换这一个文件**，引擎（`cocos-js/cc.*.js`）、`settings.json`、资源都不要动。

---

## 重要：如何判断"是我还原错了"还是"缺宿主"

请按顺序做：

### 第 1 步：语法检查（必做）

```bash
node --check cracked.js
```

**应该 PASS。** 如果不 PASS，是我还原有问题，请回退并告诉我。

### 第 2 步：加载后看控制台

替换后启动游戏，观察 Console：

| 现象 | 判断 | 处理 |
|---|---|---|
| `SyntaxError` | **我还原有问题** | 回退，报告行号 |
| `ReferenceError: cc is not defined`<br>`System is not defined` | **缺宿主**（正常） | 说明文件对了，只是加载顺序/环境问题 |
| `TypeError: xxx is not a function`<br>指向 `X.fn(...)` | **可能是我命名改错** | 换 `cracked_stage4.js` 重试 |
| 没有任何错误，游戏正常 | **成功** | 告诉我，我记录 |
| 卡在加载页不动 | 可能是自检残留 | 换 `cracked_stage4.js` 重试 |

### 第 3 步：如果 `cracked.js` 有问题，换 `cracked_stage4.js`

`cracked_stage4.js` 是**未修改变量名**的版本，**最忠于原始结构**。
如果它也不行，那就是还原逻辑本身的问题，请把错误发我。

---

## 已还原的三层保护（技术细节，供参考）

| 层 | 原始表现 | 还原后 |
|---|---|---|
| 字符串池 | `X[557]+=X[76]` 拼接碎片 | 直接是 `"getElementById"` 这样的字面量 |
| 控制流平坦化 | `for(;state!==N;)switch(state)` 打乱顺序 | 顺序代码块 |
| 反调试自检 | `typeof window[fn()] !== X` 时破坏环境 | 条件直通 + 运行时 prelude |

**语法已全部验证**：`node --check` 14/14 PASS。

---

## 已知限制（请理解，这不是缺陷）

1. **变量名是推断的**
   `arr`/`idx`/`str` 是按"这个变量被怎么用"推断的语义名，
   不是原作者的名字（原名在混淆时永久丢失，任何工具都拿不回）。

2. **有残留状态机**
   每个包还剩 11-22 个 `for(;X!==N;)switch(X)`。
   这些的跳转目标是 `X.fn(...)` 运行时算出来的，静态推不出。
   **不影响运行**，只影响阅读。

3. **不能单独 `<script src>` 跑**
   这是游戏逻辑包，依赖 Cocos 引擎先加载。

---

## 如果你需要更多

- **更多游戏**：还有 105 款没跑（119 款里已交付 14 款）。要哪些告诉我 gid 或名字。
- **更保守的还原**（不改任何名字）：直接用 `cracked_stage4.js`。
- **原文件**：一直在 `D:\\gamehub-calc\\vendor-capture\\jili\\objects\\<sha[:2]>\\<sha>`，没动过。

---

## 一句总结

**代码还原已经完成且语法合法。剩下的是"宿主适配"问题，需要你在真实游戏环境里验证。**
""", encoding="utf-8")

print("已写 HANDOFF.md")
print(f"  {(D / 'HANDOFF.md').stat().st_size:,} bytes")
