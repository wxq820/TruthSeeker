"""D6: 混合检索 —— 向量检索 + BM25 关键词检索 + RRF 融合 + 元数据过滤。

设计约束：
- 全链路本地、零外网、零新增依赖；BM25 用纯 Python 实现。
- 向量召回取 top-N，BM25 在相同候选集上排序，再按 RRF 融合。
- 元数据过滤在两路之前生效，支持 source_type / doc_id / heading_path。
- 不改变 D4 纯向量基线的任何文件。
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Callable, Dict, List, Optional, Sequence

from rag.cleaning import clean_text
from rag.retriever import Retriever

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]+")


def tokenize(text: str) -> List[str]:
    """中英混合分词：英文/数字按词，中文按单字（bigram 在 bm25 中补充）。"""
    tokens = _TOKEN_RE.findall(text.lower())
    cjk = [ch for ch in text if "\u4e00" <= ch <= "\u9fff"]
    tokens.extend(cjk)
    # 中文 bigram 提升专有短语区分度
    tokens.extend("".join(pair) for pair in zip(cjk, cjk[1:]))
    return tokens


class BM25:
    """经典 BM25（k1=1.5, b=0.75），纯 Python 实现。"""

    def __init__(self, documents: Sequence[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.docs = [tokenize(d) for d in documents]
        self.n = len(self.docs)
        self.avgdl = sum(len(d) for d in self.docs) / self.n if self.n else 0.0
        self.tf: List[Counter] = [Counter(d) for d in self.docs]
        df: Counter = Counter()
        for d in self.docs:
            df.update(set(d))
        self.idf = {
            term: math.log(1.0 + (self.n - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }

    def scores(self, query: str) -> List[float]:
        terms = tokenize(query)
        out = [0.0] * self.n
        for i, tf in enumerate(self.tf):
            dl = len(self.docs[i])
            for term in terms:
                freq = tf.get(term, 0)
                if not freq:
                    continue
                denom = freq + self.k1 * (1 - self.b + self.b * dl / self.avgdl) if self.avgdl else freq
                out[i] += self.idf.get(term, 0.0) * freq * (self.k1 + 1) / denom
        return out


def rrf_fuse(rankings: Sequence[Sequence[str]], k: int = 60) -> List[str]:
    """加权倒数排名融合：RRF(d) = Σ 1/(k + rank(d))，稳定按首次出现顺序打破平局。"""
    scores: Dict[str, float] = {}
    order: List[str] = []
    for ranking in rankings:
        for rank, doc_key in enumerate(ranking, start=1):
            if doc_key not in scores:
                order.append(doc_key)
            scores[doc_key] = scores.get(doc_key, 0.0) + 1.0 / (k + rank)
    return sorted(order, key=lambda key: (-scores[key], order.index(key)))


class HybridRetriever:
    """向量 + BM25 混合检索器；复用 D3 Retriever 的向量库与 embedding。"""

    def __init__(self, retriever: Retriever, rrf_k: int = 60, candidate_k: int = 20) -> None:
        self.retriever = retriever
        self.rrf_k = rrf_k
        self.candidate_k = candidate_k

    @staticmethod
    def _key(result: Dict[str, Any]) -> str:
        return f"{result['doc_id']}::{result['chunk_index']}::{result['start_char']}"

    def _filter(self, results: List[Dict[str, Any]], filters: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not filters:
            return results
        allowed: List[Callable[[Dict[str, Any]], bool]] = []
        if filters.get("source_type"):
            values = set(filters["source_type"] if isinstance(filters["source_type"], (list, tuple, set)) else [filters["source_type"]])
            allowed.append(lambda r: r.get("source_type") in values)
        if filters.get("doc_id"):
            values = set(filters["doc_id"] if isinstance(filters["doc_id"], (list, tuple, set)) else [filters["doc_id"]])
            allowed.append(lambda r: r.get("doc_id") in values)
        if filters.get("heading_path_contains"):
            needle = str(filters["heading_path_contains"])
            allowed.append(lambda r: needle in r.get("heading_path", ""))
        return [r for r in results if all(check(r) for check in allowed)]

    def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        vector_weight: float = 1.0,
        keyword_weight: float = 1.0,
    ) -> List[Dict[str, Any]]:
        """先过滤，再向量+BM25 两路召回，用 RRF 融合后返回 top_k。"""
        all_chunks = self.retriever.store.all_chunks()  # type: ignore[attr-defined]
        results = [
            {
                "doc_id": c.doc_id, "doc_name": c.doc_name, "version": c.version,
                "chunk_index": c.chunk_index, "start_char": c.start_char, "end_char": c.end_char,
                "heading_path": c.heading_path, "source_type": c.source_type,
                "content": c.content, "search_text": clean_text(c.content), "score": 0.0,
            }
            for c in all_chunks
        ]
        results = self._filter(results, filters)
        if not results:
            return []

        # 向量路：在过滤后的候选上计算相似度（语义）
        q = self.retriever.embedder.embed(query)
        import numpy as np
        q_arr = np.asarray(q, dtype=np.float32)
        q_norm = float(np.linalg.norm(q_arr))
        vector_scores: Dict[str, float] = {}
        if q_norm:
            for r in results:
                v = np.asarray(self.retriever.embedder.embed(r["search_text"]), dtype=np.float32)
                v_norm = float(np.linalg.norm(v))
                vector_scores[self._key(r)] = float(np.dot(q_arr, v) / (q_norm * v_norm)) if v_norm else 0.0
        vector_rank = sorted(vector_scores, key=lambda k: (-vector_scores[k], k))

        # 关键词路：BM25 对同一批候选打分
        bm25 = BM25([r["search_text"] for r in results])
        kw_scores = bm25.scores(query)
        paired = sorted(
            zip((self._key(r) for r in results), kw_scores),
            key=lambda x: (-x[1], x[0]),
        )
        keyword_rank = [key for key, score in paired if score > 0]

        # 加权 RRF：把权重作用于倒数排名分数
        scores: Dict[str, float] = {}
        keys: List[str] = []
        for ranking, weight in ((vector_rank, vector_weight), (keyword_rank, keyword_weight)):
            for rank, key in enumerate(ranking[: self.candidate_k], start=1):
                if key not in scores:
                    keys.append(key)
                scores[key] = scores.get(key, 0.0) + weight / (self.rrf_k + rank)
        sorted_keys = sorted(keys, key=lambda k: (-scores[k], keys.index(k)))
        # D6 校准：把融合分数归一化到 [0,1]，与拒答阈值 0.15 同一量纲，
        # 否则 RRF 原始分（~0.016）会被全部误判为证据不足。
        max_score = scores[sorted_keys[0]] if sorted_keys else 1.0
        normalized = {
            k: (scores[k] / max_score if max_score > 0 else 0.0) for k in keys
        }
        fused = sorted_keys[:top_k]

        by_key = {self._key(r): r for r in results}
        out = []
        for key in fused:
            r = dict(by_key[key])
            r["score"] = round(normalized[key], 6)
            r["raw_rrf_score"] = round(scores[key], 6)
            r["vector_score"] = round(vector_scores.get(key, 0.0), 4)
            out.append(r)
        return out
