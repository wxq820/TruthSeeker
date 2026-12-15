"""
D3: Embedding 封装 —— 全链路本地，不调任何外网 API。

两种实现：
  - MockEmbedder: 确定性字符 bigram 哈希向量，CI 用，不下载模型
  - BgeEmbedder: bge-small-zh-v1.5（中文优化，512 维），懒加载 sentence-transformers

MockEmbedder 不是"随机占位"——相同/相近文本产生相近向量，让离线测试能验证
检索排序逻辑，而不只是验证数据结构。
"""

import hashlib
import logging
from typing import List, Optional, Protocol

import numpy as np

logger = logging.getLogger("truthseeker.rag.embedder")

DEFAULT_DIM = 512
DEFAULT_MODEL_NAME = "BAAI/bge-small-zh-v1.5"


class Embedder(Protocol):
    """Embedding 接口：所有实现返回 L2 归一化后的向量。"""

    @property
    def dimension(self) -> int: ...
    @property
    def model_name(self) -> str: ...
    def embed(self, text: str) -> List[float]: ...
    def embed_batch(self, texts: List[str]) -> List[List[float]]: ...


class MockEmbedder:
    """确定性字符 bigram 哈希 embedding，零依赖、可复现。

    用 unigram + bigram 的哈希分桶到固定维度，TF 加权后 L2 归一化。
    中文文本共享字符越多，余弦相似度越高 —— 足以验证检索排序。
    """

    def __init__(self, dim: int = DEFAULT_DIM) -> None:
        self._dim = dim

    @property
    def dimension(self) -> int:
        return self._dim

    @property
    def model_name(self) -> str:
        return f"mock-bigram-{self._dim}"

    def _feature_tokens(self, text: str) -> List[str]:
        cleaned = "".join(ch for ch in text if not ch.isspace())
        if not cleaned:
            return []
        tokens = [cleaned] if len(cleaned) == 1 else list(cleaned)
        tokens += [cleaned[i:i + 2] for i in range(len(cleaned) - 1)]
        return tokens

    def embed(self, text: str) -> List[float]:
        vec = np.zeros(self._dim, dtype=np.float32)
        for token in self._feature_tokens(text):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % self._dim
            sign = 1.0 if digest[4] & 1 else -1.0
            vec[idx] += sign
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec.tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        return [self.embed(t) for t in texts]


class BgeEmbedder:
    """bge-small-zh-v1.5：中文效果优于通用 sentence-transformers 默认模型。

    模型权重下载到 data/models/（加入 .gitignore）；首次运行需联网，之后离线可用。
    sentence-transformers 为可选依赖：只有实例化本类时才 import，
    CI 用 MockEmbedder 不触发下载。
    """

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL_NAME,
        cache_dir: Optional[str] = None,
        dimension: int = 512,
    ) -> None:
        self._model_name = model_name
        self._cache_dir = cache_dir
        self._dim = dimension
        self._model = None  # 懒加载
        self._load_error: Optional[str] = None

    @property
    def dimension(self) -> int:
        return self._dim

    @property
    def model_name(self) -> str:
        return self._model_name

    def _ensure_model(self) -> None:
        if self._model is not None:
            return
        if self._load_error:
            raise RuntimeError(self._load_error)
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            self._load_error = (
                "sentence-transformers 未安装；请 pip install sentence-transformers "
                "或使用 MockEmbedder"
            )
            raise RuntimeError(self._load_error) from exc

        kwargs = {}
        if self._cache_dir:
            kwargs["cache_folder"] = self._cache_dir
        logger.info("Loading local embedding model %s (cache=%s)", self._model_name, self._cache_dir)
        self._model = SentenceTransformer(self._model_name, **kwargs)
        actual = self._model.get_sentence_embedding_dimension()
        if actual != self._dim:
            logger.warning("Embedding dimension mismatch: expected %d, got %d", self._dim, actual)
            self._dim = actual

    def embed(self, text: str) -> List[float]:
        self._ensure_model()
        vec = self._model.encode(text, normalize_embeddings=True, show_progress_bar=False)
        return vec.tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        self._ensure_model()
        vectors = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [v.tolist() for v in vectors]


def create_embedder(kind: str = "mock", **kwargs) -> Embedder:
    """工厂：kind = 'mock'（默认）或 'bge'。"""
    if kind == "mock":
        return MockEmbedder(**kwargs)
    if kind == "bge":
        return BgeEmbedder(**kwargs)
    raise ValueError(f"unknown embedder kind: {kind!r}")
