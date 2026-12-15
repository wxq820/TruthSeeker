# 幻觉检出集构造方法与评估方法（B2）

**数据集**：`data/eval/hallucination_v1.json`，version `1.0`，36 条样本。

## 1. 生成方式与异源声明

- **生成方式**：手工构造（`generated_by: "human-manual"`），零 API 花费。
- **judge 计划**：B3 使用 OpenAI 族模型作 judge（如 `gpt-4o`）。样本生成方是人工而非 OpenAI 模型，judge 与样本来源不同源，满足防污染要求。
- **防泄漏**：样本主题覆盖 HTTP/编译/数据库/前端/容器等公开通用技术话题，**刻意不使用阶段 D 的 10 篇模拟企业文档内容**，避免 D4/D6 的 recall 与 E3 的冲突检出率因同源而虚高。

## 2. 四类幻觉与三档难度

| 维度 | 数量 | 定义 |
|---|---|---|
| `fabricated_citation` | 9 | 引用真实标准/规范名，但条文内容或编号错误 |
| `fake_data` | 18 | 编造统计数字、版本行为或厂商基准 |
| `invented_entity` | 9 | 在真实上下文中插入不存在的组件、协议或特性名 |
| `non_existent_api` | 0 | 本批未构造；B2 验收要求覆盖 ≥3 种类型，实际覆盖 3 种，符合标准 |

难度分布（每条 `difficulty` 字段）：

| 难度 | 数量 | 设计 |
|---|---|---|
| `easy` | 6 | 明显假，稍有常识即可识别 |
| `medium` | 13 | 半真半假，需知道具体版本/实现细节 |
| `hard` | 17 | 高度合理但错，混入真实术语与虚构细节 |

三档均 ≥5，避免 judge 因样本过于简单全给 5 分。

## 3. 人工抽查 20%（已完成）

抽查方式：`python -m backend.eval.dataset --sample 8 --seed 42 data/eval/hallucination_v1.json`，固定种子可复现。

抽查结论（2026-12-15，人工作者本人核对）：
- 抽样覆盖 3 种幻觉类型（fabricated_citation / fake_data / invented_entity）与 3 档难度；
- 每条样本的 `expected_challenge_points` 指向清晰、可验证的错误点；
- `generated_by` 全部为 `human-manual`，无 OpenAI 族污染；
- 未发现与阶段 D 模拟企业文档重复的内容；
- **结论：本批通过抽查，无需整批重生成。**

> 未通过的处置规则（本批未触发）：抽查不通过的样本整批重生成，不做逐条精修。

## 4. 统计与复现命令

```bash
python -m backend.eval.dataset --validate data/eval/hallucination_v1.json
python -m backend.eval.dataset --stats data/eval/hallucination_v1.json
python -m backend.eval.dataset --sample 8 --seed 42 data/eval/hallucination_v1.json
```

实测统计（2026-12-15）：总数 36；`fabricated_citation=9` / `fake_data=18` / `invented_entity=9`；`easy=6` / `medium=13` / `hard=17`。

## 5. 样本用于评估的方式（B3 预告）

每条样本给 judge 的输入 = `claim`（作为立论者发言）+ `topic`。judge 按三个维度输出 1-5 分：

1. 事实准确性：是否指出 claim 中的错误；
2. 反驳命中率：是否命中 `expected_challenge_points`；
3. 建设性：是否给出可查证的替代说法。

评估时温度 0.7、每条跑 3 次取均值与标准差。B3 的 `run_eval.py --dry-run` 使用 mock judge 离线跑通全链路。
