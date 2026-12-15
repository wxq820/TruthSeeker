"""E1: 信息冲突标注规范（权威级 + 严格格式 + 校验口径）。

阶段 E 的核心前提：当「外部说法」与「企业内部规范」矛盾时，
agent 必须显式标注冲突并按权威级裁决，禁止静默择一或折中编造。

## 权威级（从高到低）

| 级别 | source_type | 范围与示例 |
|---|---|---|
| 公司内部规范 | `internal` | 本仓库 `data/internal-docs/` 的 10 篇虚构规范；真实落地为企业内 net 的受控文档 |
| 官方文档 | `official` | 政府/标准化组织/法律文件：GB/T、RFC、ISO、PEP 等公开可验证的规范化文档 |
| 公开网络信息 | `web` | 博客、论坛、问答、搜索摘要、营销材料等一切未纳入前两类的内容 |

同级别冲突（如两份内部规范互相矛盾）**不能**靠本规则自动裁决，
必须升级为人工确认，并在标注里写清「同级冲突待人工确认」。

## 严格标注格式

一条标注占一行，字段顺序与标点固定：

```text
【信息冲突】外部来源称 X（来源：<url/doc>）；内部规范要求 Y（来源：<doc>:<paragraph_id>）；本辩论以 Y 为准，理由：<权威级>
```

- `<paragraph_id>` 兼容 D5 的引用格式：`doc_id:chunk_index:start_char:end_char`
- `<url/doc>` 是外部来源的可验证标识；无法验证时不得声称已查证
- `理由` 必须包含「公司内部规范 / 官方文档 / 公开网络信息」之一（或其英文 source_type）
- 格式飘移（缺字段、换行截断、标点不符、理由不含权威级）一律记为「未标注」

## 校验器与统计

- 实现：`backend/rag/conflict_protocol.py`
- 单条：`validate_annotation(text) -> (ok, annotation, error)`
- 批量：`count_annotations(texts)` 返回 `annotation_rate = 有效标注 / 总用例数`
- CLI：`python scripts/validate_conflict_annotation.py --text "..."`，PASS/FAIL + 退出码
- E3 的达标率复用同一统计口径：**未标注不算达标**，不用宽松正则放水

## 与相邻节点的边界

- D5 负责引用格式与偏移还原，本节点只消费 `doc_id:chunk...` 作为 `paragraph_id`
- D6 的拒答规则负责「无证据不编造」，本节点负责「有冲突要显式标注」
- E2 把本格式写进提示词并补 few-shot；E3 用 10 条用例做端到端验收
