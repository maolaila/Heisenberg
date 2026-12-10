# JILI 受保护游戏清单（119 款）

> 来源：`D:\gamehub-calc\vendor-capture\jili\protected.json`
> 数据：119 款**全部** `kind = client-protection`
> 采集时间：2026-12-08

---

## 1. 最关键的一条

**119 款游戏的 `why` 字段完全相同：**

> 打开后没有登录、没有任何游戏服务器请求，客户端停在加载页
> （**客户端自带的代码防护 Jscrambler 自检失败后破坏运行环境**）

**这就是"为什么要破解 Jscrambler"的商业理由**：
不是好奇，而是这 **119 款游戏因此全都跑不起来**。

---

## 2. 规模

| 项 | 值 |
|---|---|
| 游戏总数（games/） | 130 |
| **受保护（protected.json）** | **119** |
| 有 heibaoBuild | 118 |
| heibaoBuild 合计 | **4,289.9 MB** |
| 引擎版本 | 全部 **3.6.2** |
| objects 去重文件 | **96,746 个** |
| objects 总大小 | **9,771 MB** |

---

## 3. 目录结构（实测）

```
D:\gamehub-calc\vendor-capture\jili\
├── protected.json                   119 款清单（含 why / heibaoBuild）
├── games\<gid>\
│   ├── full\          manifest.jsonl (原始站)   + summary.json
│   ├── full-heibao\   manifest.jsonl (黑豹站)   + summary.json
│   ├── client-en\     manifest.jsonl (英文站)   + shots/
│   └── attempts-*.json / step-*.json / done.json
├── objects\<sha[:2]>\<sha>           ← 文件本体，按 sha 前两位分包
└── shared\                           公共框架（aeon 等，只存一份）
```

**关键**：`games/<gid>/full/` 里**只有 manifest，没有文件本体**。
文件本体一律在 `objects/<sha256 前两位>/<完整 sha256>`。

### manifest.jsonl 行格式

```json
{"kind":"page-ref","probe":true,
 "u":"https://casino-wbgame.jiligames.com/nightclub/cocos-js/cc.2d95e.js",
 "status":200,"len":2648520,
 "sha256":"f142c7eb612663bb5ba568f915e77cdabdf8fd84543ed196d3a6d3d8569777b7",
 "src":"browser"}
```

取文件：`objects/f1/f142c7eb612663...`

---

## 4. 单款游戏的 js 构成（以 gid=76 Party Night 为例）

| 文件 | 大小 | 性质 |
|---|---|---|
| `cocos-js/cc.2d95e.js` | **2,648,520** | Cocos 引擎（业务代码，非混淆） |
| `assets/main/index.9cc88.js` | 1,222,008 | 主资源索引 |
| `cocos-js/spine.asm-BCCB8IGt.js` | 362,717 | Spine 运行时 |
| `assets/game/index.61245.js` | 149,102 | 游戏逻辑 |
| `src/polyfills.bundle.*.js` | 6,467 | polyfill |
| `src/system.bundle.*.js` | 12,259 | SystemJS |

**注意**：引擎文件 `cc.*.js` 是 2.6MB 但**未混淆**（S0_plain）。
需要破解的是**游戏逻辑层**（`assets/game/index.*.js`）和部分 `chunks/bundle.*.js`。

---

## 5. 已有样本的形态分布（48 个去重 js，>200KB）

| 形态 | 数量 | 说明 |
|---|---|---|
| `S0_plain` | 41 | 未混淆（引擎代码为主） |
| **`S2_pool_flat`** | **7** | **真 Jscrambler（池 + 平坦化）** |

7 个真混淆样本合计 11.1 MB，最大 4.57 MB。

---

## 6. 破解策略（针对这 119 款）

```
每款游戏
  ↓
1. 从 manifest 找 js（.js + len>150KB + objects 存在）
2. 按大小排序，优先最大的（通常是游戏逻辑层）
3. 逐个跑 autocrack
     detect -> unescape -> locate/inline -> deflatten -> antidebug -> naming
4. 自检：syntax PASS + 状态机降≥90% + 池引用降≥80% + cleanliness≥70
5. 通过的：输出到 runs/<gid>/，标记 can_send_cloud
```

**判据（这是"通用"的核心）**：
- `S0_plain` 的包**不需要破解**，直接可用
- `S2_pool_flat` 才需要走完整流程
- 用 `avg_case_gap` 区分"真混淆"和"引擎业务 switch"（116 vs 1348）

---

## 7. 待验证（正在跑）

- [ ] 随机抽 10 款不同游戏，跑完整流程，统计通过率
- [ ] 确认"游戏逻辑层"是否为 S2、引擎层是否为 S0
- [ ] 破解后的代码能否让游戏真的跑起来（需浏览器验证）

---

## 8. 商业/工程价值

| 项 | 值 |
|---|---|
| 受影响游戏 | **119 款** |
| 数据量 | 4.29 GB（heibaoBuild）/ 9.77 GB（objects 全量） |
| 阻塞原因 | **单一**：Jscrambler 自检失败 |
| 破解后 | 119 款全部可尝试运行 |

**这意味着：一次通用破解能力的建立，解锁 119 款游戏。**
