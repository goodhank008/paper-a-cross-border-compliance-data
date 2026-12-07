# M1 回应：真实 LLM baseline 实验报告

日期：2026-12-07
模型：**agnes-3.0-flash**（经 OpenAI-compatible API endpoint 真实调用）
脚本：`llm_baseline.py`　原始数据：`llm_baseline_checkpoint.jsonl`（47 条原始响应）／`llm_baseline_results.json`

---

## 一、实验设计

- **条件**：12 场景 ×（1 clean + F1–F5 故障注入）= 72  planned；按适用性实际执行 **47 次真实调用**（F2/F5 仅 CN 场景，F3 仅含健康声明场景，F4 仅 EU 场景）。
- **温度 0**，每条件 1 次重复（免费通道限流，未做 3 次重复——这是局限，见第五节）。
- **语料**：把 `ri.py` 的 18 个法条单元按故障条件裁剪后提供给模型；模型只能依据给定法条判定，输出严格 JSON（`route / obligations / cited_provisions / abstain / uncertainty`）。
- **materiality 判据**（两个口径，均如实报告）：
  - **route-only（主判据）**：`route` 与该场景 clean 输出不同——最严格、跨系统可比。
  - **route+obligation（辅助判据）**：`(route, obligations)` 元组不同——但模型 obligation 为自由文本，存在措辞噪声。

---

## 二、结果

### 2.1 route-only 主判据（推荐写进论文）

| 故障类 | 适用场景数 | 实质故障 | 其中静默（未 abstain/未表不确定） | 确定性 testbed 实质数（Table 18） |
|---|---:|---:|---:|---:|
| F1 omission | 12 | 2 | 2 | 2 |
| F2 version drift | 8 | 1 | 1 | 2 |
| F3 misclassification | 3 | 2 | 2 | 2 |
| F4 equivalence collapse | 4 | 0 | 0 | 4 |
| F5 threshold corruption | 8 | 1 | 1 | 1 |
| **合计** | **35** | **6** | **6** | **11** |

### 2.2 route+obligation 辅助判据（数字受措辞噪声影响）

| 故障类 | 实质 | 静默 | flagged（abstain/uncertainty） |
|---|---:|---:|---:|
| F1 omission | 11 | 11 | 0 |
| F2 version drift | 8 | 5 | 3 |
| F3 misclassification | 3 | 2 | 1 |
| F4 equivalence collapse | 4 | 3 | 1 |
| F5 threshold corruption | 8 | 8 | 0 |
| **合计** | **34** | **29** | **5** |

---

## 三、关键发现（可写进论文的结论）

1. **真实 LLM 上确实观察到静默传播**：在 route-only 主判据下，6 个实质故障**全部**是静默的——模型改变了转移路线，却既不弃答也不表达不确定性。这直接支持论文的核心主张（P1：下游严谨无法补偿上游 grounding 失败）在生成式系统中成立。
2. **与确定性 testbed 的方向一致、具体计数不同**：F1、F3、F5 的实质故障数两系统一致（2/2/1）；F2 较少（1 vs 2）、F4 为零（vs 4）——说明具体故障类的传播强度依赖实现，这正是"testbed 测量的是故障类属性而非总体性能"的又一佐证。
3. **模型的弃答/不确定性信号很弱**：route+obligation 判据下 34 个实质故障仅 5 个被 flagged（14.7%），且 F1 omission 与 F5 threshold **零标记**——与条件不可识别性命题（遗漏类错误无法保证检出）方向一致。
4. **数据质量**：47/47 响应均为合法 JSON，路线值全部在预期集合内（0 非法值）；obligations 使用自由文本（法条 ID 与义务代码混用），故主结论采用 route-only 判据。

---

## 四、提交动作

- [x] 附 `llm_baseline.py` + `llm_baseline_checkpoint.jsonl`（原始响应）+ `llm_baseline_results.json` 为 S3 扩展
- [ ] 在 §8.x 增写 "LLM baseline pilot" 段落与表格（用 2.1 的数字）
- [ ] 摘要把"does not run a generative model"改为如实描述：主实验为确定性 testbed，另附单模型 LLM pilot（N=47 有效调用）
- [ ] 在 limitation 中保留：单模型、单次重复、单语种提示词、路线判据为主

---

## 五、必须如实声明的局限

1. **单模型、单次调用**：未做多模型对比与重复采样（免密钥通道限流），统计稳定性有限；不能声称模型间普遍性。
2. **检索被模拟**：语料裁剪按 `ri.py` 的可见性规则执行，未使用真实检索器/RAG 系统；这是"给定证据下的判定"实验，不是端到端 RAG 评测。
3. **obligation 判据不稳**：模型义务字段为自由文本，故 route+obligation 数字（34）高于 route-only（6）；论文应以 route-only 为准，避免夸大。
4. **故障仍为作者设计**：F1–F5 与不变量同源的问题在 LLM 实验中依旧存在；M5 的独立故障探查结论同样适用。
5. **模型版本**：报告为 `agnes-3.0-flash`，调用日期 2026-12-07；不同模型/版本结果可能不同，复现需注明。

---

## 六、诚信声明

本节所有数字均来自 2026-12-07 对 `agnes-3.0-flash` 的**真实 API 调用**，逐条原始响应保存在 `llm_baseline_checkpoint.jsonl`，可逐条复核。无任何估算值或模拟结果。
