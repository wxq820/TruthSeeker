"""
Context 压缩引擎模块
当对话上下文过长时，自动压缩并提取共识与分歧
"""

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime

from core.model_gateway import get_gateway, LLMResponse
from core.prompt_engine import get_prompt_engine

logger = logging.getLogger(__name__)


class ContextCompressor:
    """
    Context 压缩引擎
    
    功能：
    1. 检测上下文长度是否超过阈值
    2. 调用压缩 Agent 提取共识与分歧
    3. 生成精简版上下文
    """
    
    def __init__(
        self,
        token_threshold: int = 150000,
        compression_ratio: float = 0.3
    ):
        self.token_threshold = token_threshold
        self.compression_ratio = compression_ratio
        self.gateway = get_gateway()
        self.prompt_engine = get_prompt_engine()
    
    def count_tokens(self, text: str) -> int:
        """估算文本 token 数量"""
        return self.gateway.count_tokens(text)
    
    def should_compress(self, context: str) -> bool:
        """判断是否需要压缩"""
        token_count = self.count_tokens(context)
        return token_count > self.token_threshold
    
    async def compress(
        self,
        long_context: str,
        compressor_model_id: str = None
    ) -> Optional[Dict[str, str]]:
        """
        执行上下文压缩
        
        Args:
            long_context: 需要压缩的长上下文
            compressor_model_id: 压缩使用的模型 ID，默认使用第一个可用模型
        
        Returns:
            压缩结果，包含：
            - consensus: 共识点
            - disputes: 遗留分歧
            - omissions: 关键遗漏
            - summary: 精简摘要
        """
        if not self.should_compress(long_context):
            logger.info("Context does not need compression")
            return None
        
        # 获取压缩模型
        if not compressor_model_id:
            enabled_models = self.gateway.get_enabled_models()
            if not enabled_models:
                logger.error("No enabled models available for compression")
                return None
            compressor_model_id = enabled_models[0].id
        
        logger.info(f"Starting context compression with model: {compressor_model_id}")
        
        try:
            # 构建压缩 Prompt
            messages = self.prompt_engine.build_compressor_prompt(long_context)
            
            # 调用模型
            response = await self.gateway.achat(
                model_id=compressor_model_id,
                messages=messages,
                temperature=0.3,
                max_tokens=2000
            )
            
            if response.error:
                logger.error(f"Compression failed: {response.error}")
                return None
            
            # 解析压缩结果
            result = self._parse_compression_result(response.content)
            
            logger.info(
                f"Compression complete. "
                f"Original: {self.count_tokens(long_context)} tokens, "
                f"Compressed summary: {self.count_tokens(result.get('summary', ''))} tokens"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Compression error: {e}")
            return None
    
    def _parse_compression_result(self, content: str) -> Dict[str, str]:
        """解析压缩结果"""
        result = {
            "consensus": "",
            "disputes": "",
            "omissions": "",
            "summary": content
        }
        
        # 尝试解析结构化输出
        sections = {
            "【当前共识】": "consensus",
            "【遗留分歧】": "disputes", 
            "【关键遗漏】": "omissions",
            "【精简摘要】": "summary"
        }
        
        lines = content.split("\n")
        current_section = None
        current_content = []
        
        for line in lines:
            # 检查是否是新的section header
            matched = False
            for header, key in sections.items():
                if header in line:
                    # 保存上一个section
                    if current_section:
                        result[current_section] = "\n".join(current_content).strip()
                    current_section = key
                    current_content = []
                    matched = True
                    break
            
            if not matched and current_section:
                current_content.append(line)
        
        # 保存最后一个section
        if current_section:
            result[current_section] = "\n".join(current_content).strip()
        
        return result
    
    def build_compressed_context(
        self,
        compression_result: Dict[str, str],
        user_requirement: str,
        round_num: int
    ) -> str:
        """
        构建压缩后的上下文字符串
        
        用于传递给下一个模型，保持信息完整性的同时大幅减少 Token
        """
        parts = [
            f"【第 {round_num} 轮压缩后上下文】",
            f"原始需求：{user_requirement}",
            "",
            f"=== 已达成共识 ===\n{compression_result.get('consensus', '暂无')}",
            "",
            f"=== 遗留分歧 ===\n{compression_result.get('disputes', '暂无')}",
            "",
            f"=== 关键遗漏 ===\n{compression_result.get('omissions', '暂无')}",
            "",
            f"=== 精简摘要 ===\n{compression_result.get('summary', '')}"
        ]
        
        return "\n".join(parts)
    
    def get_compression_stats(
        self,
        original_context: str,
        compressed_result: Optional[Dict[str, str]]
    ) -> Dict[str, Any]:
        """获取压缩统计信息"""
        original_tokens = self.count_tokens(original_context)
        
        stats = {
            "original_tokens": original_tokens,
            "needs_compression": self.should_compress(original_context),
            "threshold": self.token_threshold,
            "compression_ratio": original_tokens / self.token_threshold if original_tokens > 0 else 0
        }
        
        if compressed_result:
            summary = compressed_result.get("summary", "")
            stats["compressed_tokens"] = self.count_tokens(summary)
            stats["compression_savings"] = original_tokens - self.count_tokens(summary)
        
        return stats


class StreamingCompressor:
    """
    流式压缩器 - 用于实时监控和压缩
    
    在长对话过程中持续监控 Token 数量，
    必要时在轮次之间进行压缩
    """
    
    def __init__(self, compressor: ContextCompressor):
        self.compressor = compressor
        self.accumulated_tokens = 0
        self.last_compress_round = 0
    
    def update_token_count(self, tokens: int):
        """更新累计 Token 数量"""
        self.accumulated_tokens += tokens
    
    def check_and_compress(self) -> bool:
        """检查是否需要压缩"""
        return self.compressor.should_compress(
            f"Accumulated context ~{self.accumulated_tokens} tokens"
        )
    
    def reset(self):
        """重置计数器"""
        self.accumulated_tokens = 0
        self.last_compress_round = 0


# 全局压缩器实例
_compressor: Optional[ContextCompressor] = None


def get_compressor(
    token_threshold: int = 150000,
    compression_ratio: float = 0.3
) -> ContextCompressor:
    """获取压缩器单例"""
    global _compressor
    if _compressor is None:
        _compressor = ContextCompressor(token_threshold, compression_ratio)
    return _compressor
