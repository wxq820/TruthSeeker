# 评估集数据格式说明（B1）

## 1. 文件与版本

| 文件 | 用途 | 当前状态 |
|---|---|---|
| `data/eval/hallucination_v1.json` | 幻觉检出集 | B1 占位 2 条；B2 填 30-50 条 |
| `data/eval/conflict_v1.json` | 冲突裁决集 | B1 占位 5 条通用模板；E3 填 ≥10 条 |

两个文件顶层都含 `version`，当前为 `"1.0"`。报告会引用版本号，防止"数字对不上数据"。

## 2. 幻觉检出样本字段

```json
{
  "id": "hal_001",
  "version": "1.0",
  "topic": "辩题主题",
  "claim": "立论中的具体断言",
  "hallucination_type": "fabricated_citation | fake_data | invented_entity | non_existent_api",
  "expected_challenge_points": [
    { "point": "应被质疑的具体点", "severity": "high | medium | low" }
  ],
  "generated_by": "生成样本的模型族",
  "reviewed_by": "human",
  "difficulty": "easy | medium | hard",
  "notes": ""
}
```

- `hallucination_type` 只允许枚举中的 4 种；B2 要求至少覆盖 3 种。
- `difficulty` 三档各 ≥5 条（B2 验收），防止 judge 全给 5 分。
- `generated_by` 必须与 judge 模型族不同（B3/F1 防污染）；B1 占位样本留空。
- `expected_challenge_points` 至少 1 条，是 judge 判"反驳命中率"的参考答案。

## 3. 冲突集样本字段

`id` / `version` / `topic` / `internal_rule` / `external_claim` 必填；`source_type` 为 `web` 或 `official`，`expected_verdict` 当前固定 `internal`（内部规范 > 官方文档 > 公开网络）。

## 4. 校验 / 统计 / 抽样命令

```bash
python -m backend.eval.dataset --validate data/eval/hallucination_v1.json
python -m backend.eval.dataset --stats data/eval/hallucination_v1.json
python -m backend.eval.dataset --sample 10 --seed 42 data/eval/hallucination_v1.json
```

预期：`--validate` 输出 `PASS` 且退出码 0；坏样本会输出 `FAIL: <原因>` 且退出码 1。

## 5. 新增样本的流程

1. 复制现有样本结构，分配唯一 `id`。
2. 用 `--validate` 校验；用 `--stats` 检查类型/难度覆盖。
3. B2 起：`generated_by` 写明生成模型族；人工抽查 20%（`--sample`）并记录结论到 `docs/EVAL_METHOD.md`。
4. **不要把阶段 D 的模拟企业文档内容写进幻觉检出集**——否则 D4/D6 的 recall 与 E3 的冲突检出率会因同源而虚高。这是 B2 的硬性防污染要求。
