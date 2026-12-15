"""E2: 冲突裁决提示词规则（few-shot 示例来自 D5 的真实引用格式）。"""

from __future__ import annotations

# 真实偏移：data/internal-docs/01-api-design.md 的 chunk 7 / 11 / 13。
# few-shot 用真实 doc_id / chunk_index / start:end，避免模型照抄占位符。
FEW_SHOT_EXAMPLES = [
    (
        "【信息冲突】外部来源称 自增整数 ID 索引局部性更好（来源：https://example.com/db-id-guide）；"
        "内部规范要求 对外资源标识符必须使用 UUID v4（来源：01-api-design:7:323:397）；"
        "本辩论以 对外资源标识符必须使用 UUID v4 为准，理由：公司内部规范优先"
    ),
    (
        "【信息冲突】外部来源称 版本号应写入 URL 路径（来源：https://example.com/rest-versioning）；"
        "内部规范要求 版本号只出现在请求头 X-Api-Version（来源：01-api-design:5:214:298）；"
        "本辩论以 版本号只出现在请求头 X-Api-Version 为准，理由：公司内部规范优先"
    ),
    (
        "【信息冲突】外部来源称 分页使用 page/size 参数（来源：https://example.com/pagination）；"
        "内部规范要求 分页游标须为 Base64 复合字符串（来源：01-api-design:13:727:812）；"
        "本辩论以 分页游标须为 Base64 复合字符串 为准，理由：公司内部规范优先"
    ),
]


def conflict_instruction() -> str:
    """注入辩驳者/终审者的冲突查证与标注规则。"""
    examples = "\n".join(f"{i}. {e}" for i, e in enumerate(FEW_SHOT_EXAMPLES, 1))
    return (
        "\n\n【信息冲突裁决规则】\n"
        "当你怀疑立论中的某条引用是幻觉或疑似来自网络说法时，必须调用搜索工具实际查证，"
        "或检索内部知识库；查证结果作为证据写入发言。\n"
        "若外部查证结果与内部规范矛盾，必须显式标注冲突，禁止静默择一或自行折中编造：\n"
        "【信息冲突】外部来源称 X（来源：<url>）；内部规范要求 Y（来源：<doc_id>:<chunk_index>:<start_char>:<end_char>）；"
        "本辩论以 Y 为准，理由：<权威级>\n"
        "权威级从高到低：公司内部规范（internal） > 官方文档（official，如 RFC/ISO/GB/T） > 公开网络信息（web）。\n"
        "只有依据检索结果中的原文段落才能给出肯定结论；无证据时使用「知识库未收录，无法确认」。\n"
        "引用中的 doc_id、chunk_index、start_char、end_char 必须来自检索结果，禁止编造。\n\n"
        "示例（真实内部文档片段）：\n" + examples + "\n"
    )
