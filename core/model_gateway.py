"""
模型网关模块 - 统一封装多厂商大模型 API
支持 OpenAI、Anthropic、Dashscope、Volcengine
"""

import os
import json
import logging
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, AsyncIterator, Generator
from dataclasses import dataclass
from pathlib import Path

import tiktoken

logger = logging.getLogger(__name__)


@dataclass
class ModelConfig:
    """模型配置"""
    id: str
    vendor: str
    model_name: str
    api_key: str
    base_url: Optional[str] = None
    enable: bool = True
    sort_index: int = 0


@dataclass
class LLMResponse:
    """统一响应格式"""
    content: str
    model: str
    tokens_used: int = 0
    finish_reason: str = "stop"
    error: Optional[str] = None


class BaseLLMAdapter(ABC):
    """大模型适配器基类"""
    
    def __init__(self, config: ModelConfig):
        self.config = config
        self._client = None
    
    @abstractmethod
    def chat(self, messages: list, **kwargs) -> LLMResponse:
        """同步聊天接口"""
        pass
    
    @abstractmethod
    async def achat(self, messages: list, **kwargs) -> LLMResponse:
        """异步聊天接口"""
        pass
    
    @abstractmethod
    async def stream_chat(self, messages: list, **kwargs) -> AsyncIterator[str]:
        """流式聊天接口"""
        pass
    
    @abstractmethod
    def validate_key(self) -> bool:
        """验证 API Key 是否有效"""
        pass


class OpenAIAdapter(BaseLLMAdapter):
    """OpenAI 适配器 (支持 GPT、Azure OpenAI 等兼容接口)"""
    
    def __init__(self, config: ModelConfig):
        super().__init__(config)
        self._init_client()
    
    def _init_client(self):
        try:
            from openai import OpenAI
            self._client = OpenAI(
                api_key=self.config.api_key or os.getenv("OPENAI_API_KEY"),
                base_url=self.config.base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
            )
        except Exception as e:
            logger.error(f"Failed to initialize OpenAI client: {e}")
            self._client = None
    
    def chat(self, messages: list, **kwargs) -> LLMResponse:
        if not self._client:
            return LLMResponse(content="", error="OpenAI client not initialized")
        
        try:
            response = self._client.chat.completions.create(
                model=self.config.model_name,
                messages=messages,
                temperature=kwargs.get("temperature", 0.7),
                max_tokens=kwargs.get("max_tokens", 4096),
                stream=False
            )
            
            return LLMResponse(
                content=response.choices[0].message.content or "",
                model=response.model,
                tokens_used=response.usage.total_tokens if hasattr(response, 'usage') else 0,
                finish_reason=response.choices[0].finish_reason
            )
        except Exception as e:
            logger.error(f"OpenAI chat error: {e}")
            return LLMResponse(content="", error=str(e))
    
    async def achat(self, messages: list, **kwargs) -> LLMResponse:
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.chat, messages, **kwargs)
    
    async def stream_chat(self, messages: list, **kwargs) -> AsyncIterator[str]:
        if not self._client:
            yield "Error: OpenAI client not initialized"
            return
        
        try:
            stream = self._client.chat.completions.create(
                model=self.config.model_name,
                messages=messages,
                temperature=kwargs.get("temperature", 0.7),
                max_tokens=kwargs.get("max_tokens", 4096),
                stream=True
            )
            
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            logger.error(f"OpenAI stream error: {e}")
            yield f"Error: {e}"
    
    def validate_key(self) -> bool:
        try:
            if not self._client:
                return False
            # 尝试获取模型列表验证
            self._client.models.list()
            return True
        except Exception:
            return False


class AnthropicAdapter(BaseLLMAdapter):
    """Anthropic 适配器 (Claude 系列)"""
    
    def __init__(self, config: ModelConfig):
        super().__init__(config)
        self._init_client()
    
    def _init_client(self):
        try:
            from anthropic import Anthropic
            # 如果配置了 base_url（通常是中转站），使用 OpenAI 兼容格式
            if self.config.base_url:
                from openai import OpenAI
                self._client = OpenAI(
                    api_key=self.config.api_key or os.getenv("ANTHROPIC_API_KEY"),
                    base_url=self.config.base_url
                )
                self._use_openai_format = True
            else:
                self._client = Anthropic(
                    api_key=self.config.api_key or os.getenv("ANTHROPIC_API_KEY")
                )
                self._use_openai_format = False
        except Exception as e:
            logger.error(f"Failed to initialize Anthropic client: {e}")
            self._client = None
            self._use_openai_format = False
    
    def _convert_messages(self, messages: list) -> tuple:
        """将 OpenAI 格式转换为 Anthropic 格式"""
        system = ""
        converted = []
        
        for msg in messages:
            if msg.get("role") == "system":
                system = msg.get("content", "")
            else:
                converted.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", "")
                })
        
        return system, converted
    
    def chat(self, messages: list, **kwargs) -> LLMResponse:
        if not self._client:
            return LLMResponse(content="", error="Anthropic client not initialized")

        try:
            if getattr(self, '_use_openai_format', False):
                # OpenAI 兼容格式（用于中转站）
                response = self._client.chat.completions.create(
                    model=self.config.model_name,
                    messages=messages,
                    temperature=kwargs.get("temperature", 0.7),
                    max_tokens=kwargs.get("max_tokens", 4096)
                )
                return LLMResponse(
                    content=response.choices[0].message.content or "",
                    model=response.model,
                    tokens_used=response.usage.total_tokens if hasattr(response, 'usage') else 0,
                    finish_reason=response.choices[0].finish_reason
                )
            else:
                # 原生 Anthropic 格式
                system, converted_messages = self._convert_messages(messages)
                response = self._client.messages.create(
                    model=self.config.model_name,
                    system=system,
                    messages=converted_messages,
                    temperature=kwargs.get("temperature", 0.7),
                    max_tokens=kwargs.get("max_tokens", 4096)
                )
                return LLMResponse(
                    content=response.content[0].text if response.content else "",
                    model=response.model,
                    tokens_used=response.usage.input_tokens + response.usage.output_tokens,
                    finish_reason="stop"
                )
        except Exception as e:
            logger.error(f"Anthropic chat error: {e}")
            return LLMResponse(content="", error=str(e))
    
    async def achat(self, messages: list, **kwargs) -> LLMResponse:
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.chat, messages, **kwargs)
    
    async def stream_chat(self, messages: list, **kwargs) -> AsyncIterator[str]:
        if not self._client:
            yield "Error: Anthropic client not initialized"
            return

        try:
            if getattr(self, '_use_openai_format', False):
                stream = self._client.chat.completions.create(
                    model=self.config.model_name,
                    messages=messages,
                    temperature=kwargs.get("temperature", 0.7),
                    max_tokens=kwargs.get("max_tokens", 4096),
                    stream=True
                )
                for chunk in stream:
                    if chunk.choices and chunk.choices[0].delta.content:
                        yield chunk.choices[0].delta.content
            else:
                system, converted_messages = self._convert_messages(messages)
                with self._client.messages.stream(
                    model=self.config.model_name,
                    system=system,
                    messages=converted_messages,
                    temperature=kwargs.get("temperature", 0.7),
                    max_tokens=kwargs.get("max_tokens", 4096)
                ) as stream:
                    async for text in stream.text_stream:
                        yield text
        except Exception as e:
            logger.error(f"Anthropic stream error: {e}")
            yield f"Error: {e}"
    
    def validate_key(self) -> bool:
        try:
            if not self._client:
                return False
            if getattr(self, '_use_openai_format', False):
                self._client.models.list()
            else:
                self._client.messages.create(
                    model=self.config.model_name,
                    max_tokens=1,
                    messages=[{"role": "user", "content": "hi"}]
                )
            return True
        except Exception:
            return False


class DashscopeAdapter(BaseLLMAdapter):
    """阿里通义千问适配器"""
    
    def __init__(self, config: ModelConfig):
        super().__init__(config)
        self._init_client()
    
    def _init_client(self):
        try:
            import dashscope
            dashscope.api_key = self.config.api_key or os.getenv("DASHSCOPE_API_KEY", "")
            self._client = dashscope
        except Exception as e:
            logger.error(f"Failed to initialize Dashscope: {e}")
            self._client = None
    
    def chat(self, messages: list, **kwargs) -> LLMResponse:
        if not self._client:
            return LLMResponse(content="", error="Dashscope not initialized")
        
        try:
            from dashscope import Generation
            
            # 转换消息格式
            converted_messages = []
            for msg in messages:
                if msg.get("role") == "system":
                    continue
                converted_messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", "")
                })
            
            response = Generation.call(
                model=self.config.model_name,
                messages=converted_messages,
                temperature=kwargs.get("temperature", 0.7),
                max_tokens=kwargs.get("max_tokens", 4096),
                result_format="message"
            )
            
            if response.status_code == 200:
                return LLMResponse(
                    content=response.output.choices[0].message.content,
                    model=self.config.model_name,
                    tokens_used=response.usage.total_tokens if hasattr(response, 'usage') else 0
                )
            else:
                return LLMResponse(content="", error=f"Dashscope error: {response.message}")
        except Exception as e:
            logger.error(f"Dashscope chat error: {e}")
            return LLMResponse(content="", error=str(e))
    
    async def achat(self, messages: list, **kwargs) -> LLMResponse:
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.chat, messages, **kwargs)
    
    async def stream_chat(self, messages: list, **kwargs) -> AsyncIterator[str]:
        if not self._client:
            yield "Error: Dashscope not initialized"
            return
        
        try:
            from dashscope import Generation
            
            converted_messages = []
            for msg in messages:
                if msg.get("role") == "system":
                    continue
                converted_messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", "")
                })
            
            responses = Generation.call(
                model=self.config.model_name,
                messages=converted_messages,
                temperature=kwargs.get("temperature", 0.7),
                max_tokens=kwargs.get("max_tokens", 4096),
                result_format="message",
                stream=True,
                incremental_output=True
            )
            
            for response in responses:
                if response.status_code == 200:
                    if response.output and hasattr(response.output, 'choices'):
                        for choice in response.output.choices:
                            if hasattr(choice, 'message') and hasattr(choice.message, 'content'):
                                yield choice.message.content
                else:
                    yield f"Error: {response.message}"
        except Exception as e:
            logger.error(f"Dashscope stream error: {e}")
            yield f"Error: {e}"
    
    def validate_key(self) -> bool:
        try:
            if not self._client:
                return False
            from dashscope import Generation
            response = Generation.call(
                model=self.config.model_name,
                messages=[{"role": "user", "content": "hi"}],
                max_tokens=10
            )
            return response.status_code == 200
        except Exception:
            return False


class VolcengineAdapter(BaseLLMAdapter):
    """字节豆包火山引擎适配器"""
    
    def __init__(self, config: ModelConfig):
        super().__init__(config)
        self._init_client()
    
    def _init_client(self):
        try:
            import volcenginesdkarkruntime as Ark
            self._client = Ark.Ark(
                api_key=self.config.api_key or os.getenv("VOLCENGINE_API_KEY", "")
            )
        except ImportError:
            logger.warning("Volcengine SDK not installed, using HTTP client")
            self._client = None
        except Exception as e:
            logger.error(f"Failed to initialize Volcengine client: {e}")
            self._client = None
    
    def chat(self, messages: list, **kwargs) -> LLMResponse:
        if self._client:
            return self._chat_with_sdk(messages, **kwargs)
        else:
            return self._chat_with_http(messages, **kwargs)
    
    def _chat_with_sdk(self, messages: list, **kwargs) -> LLMResponse:
        try:
            response = self._client.chat.completions.create(
                model=self.config.model_name,
                messages=messages,
                temperature=kwargs.get("temperature", 0.7),
                max_tokens=kwargs.get("max_tokens", 4096)
            )
            
            return LLMResponse(
                content=response.choices[0].message.content or "",
                model=response.model,
                tokens_used=0
            )
        except Exception as e:
            logger.error(f"Volcengine SDK chat error: {e}")
            return LLMResponse(content="", error=str(e))
    
    def _chat_with_http(self, messages: list, **kwargs) -> LLMResponse:
        """使用 HTTP 客户端调用火山引擎"""
        import httpx
        
        try:
            base_url = self.config.base_url or os.getenv("VOLCENGINE_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")
            api_key = self.config.api_key or os.getenv("VOLCENGINE_API_KEY", "")
            
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": self.config.model_name,
                "messages": messages,
                "temperature": kwargs.get("temperature", 0.7),
                "max_tokens": kwargs.get("max_tokens", 4096)
            }
            
            with httpx.Client(timeout=120) as client:
                response = client.post(
                    f"{base_url}/chat/completions",
                    headers=headers,
                    json=payload
                )
                
                if response.status_code == 200:
                    data = response.json()
                    return LLMResponse(
                        content=data["choices"][0]["message"]["content"],
                        model=data.get("model", self.config.model_name),
                        tokens_used=data.get("usage", {}).get("total_tokens", 0)
                    )
                else:
                    return LLMResponse(content="", error=f"HTTP error: {response.status_code}")
        except Exception as e:
            logger.error(f"Volcengine HTTP chat error: {e}")
            return LLMResponse(content="", error=str(e))
    
    async def achat(self, messages: list, **kwargs) -> LLMResponse:
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.chat, messages, **kwargs)
    
    async def stream_chat(self, messages: list, **kwargs) -> AsyncIterator[str]:
        if not self._client:
            yield "Error: Volcengine client not initialized"
            return
        
        try:
            stream = self._client.chat.completions.create(
                model=self.config.model_name,
                messages=messages,
                temperature=kwargs.get("temperature", 0.7),
                max_tokens=kwargs.get("max_tokens", 4096),
                stream=True
            )
            
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            logger.error(f"Volcengine stream error: {e}")
            yield f"Error: {e}"
    
    def validate_key(self) -> bool:
        try:
            response = self.chat([{"role": "user", "content": "hi"}], max_tokens=10)
            return response.error is None
        except Exception:
            return False


class ModelGateway:
    """模型网关 - 统一调度多厂商模型"""
    
    VENDOR_ADAPTERS = {
        "openai": OpenAIAdapter,
        "anthropic": AnthropicAdapter,
        "dashscope": DashscopeAdapter,
        "volcengine": VolcengineAdapter,
        "ali": DashscopeAdapter,  # 阿里 = Dashscope
        "douyin": VolcengineAdapter,  # 抖音 = Volcengine
        "baidu": None,  # 暂不支持
        "zhipu": None,  # 暂不支持
    }
    
    def __init__(self, model_pool_path: str = "config/model_pool.json"):
        self.model_pool_path = model_pool_path
        self.models: Dict[str, ModelConfig] = {}
        self.adapters: Dict[str, BaseLLMAdapter] = {}
        self._load_model_pool()
    
    def _load_model_pool(self):
        """加载模型池配置"""
        try:
            path = Path(self.model_pool_path)
            if path.exists():
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for model_data in data.get("model_list", []):
                        config = ModelConfig(**model_data)
                        self.models[config.id] = config
                        if config.enable:
                            self._create_adapter(config)
                logger.info(f"Loaded {len(self.models)} models from pool")
            else:
                logger.warning(f"Model pool file not found: {self.model_pool_path}")
        except Exception as e:
            logger.error(f"Failed to load model pool: {e}")
    
    def _create_adapter(self, config: ModelConfig) -> Optional[BaseLLMAdapter]:
        """创建适配器"""
        vendor_lower = config.vendor.lower()
        
        if vendor_lower in self.VENDOR_ADAPTERS:
            adapter_class = self.VENDOR_ADAPTERS[vendor_lower]
            if adapter_class:
                adapter = adapter_class(config)
                self.adapters[config.id] = adapter
                logger.info(f"Created adapter for {config.vendor}/{config.model_name}")
                return adapter
        
        logger.warning(f"No adapter found for vendor: {config.vendor}")
        return None
    
    def reload_model_pool(self):
        """重新加载模型池"""
        self.models.clear()
        self.adapters.clear()
        self._load_model_pool()
    
    def get_model(self, model_id: str) -> Optional[ModelConfig]:
        """获取模型配置"""
        return self.models.get(model_id)
    
    def get_enabled_models(self) -> list:
        """获取所有启用的模型"""
        return [m for m in self.models.values() if m.enable]
    
    def get_sorted_models(self) -> list:
        """获取按排序索引排列的启用模型"""
        return sorted(self.get_enabled_models(), key=lambda x: x.sort_index)
    
    def add_model(self, config: ModelConfig) -> bool:
        """添加新模型"""
        try:
            self.models[config.id] = config
            if config.enable:
                self._create_adapter(config)
            self._save_model_pool()
            return True
        except Exception as e:
            logger.error(f"Failed to add model: {e}")
            return False
    
    def update_model(self, model_id: str, **kwargs) -> bool:
        """更新模型配置"""
        if model_id not in self.models:
            return False
        
        try:
            for key, value in kwargs.items():
                if hasattr(self.models[model_id], key):
                    setattr(self.models[model_id], key, value)
            
            # 如果启用状态改变，更新适配器
            if "enable" in kwargs:
                if kwargs["enable"] and model_id not in self.adapters:
                    self._create_adapter(self.models[model_id])
                elif not kwargs["enable"] and model_id in self.adapters:
                    del self.adapters[model_id]
            
            self._save_model_pool()
            return True
        except Exception as e:
            logger.error(f"Failed to update model: {e}")
            return False
    
    def remove_model(self, model_id: str) -> bool:
        """删除模型"""
        if model_id in self.models:
            del self.models[model_id]
        if model_id in self.adapters:
            del self.adapters[model_id]
        self._save_model_pool()
        return True
    
    def validate_model_key(self, model_id: str) -> bool:
        """验证模型 API Key"""
        if model_id not in self.adapters:
            return False
        return self.adapters[model_id].validate_key()
    
    def chat(self, model_id: str, messages: list, **kwargs) -> LLMResponse:
        """统一聊天接口"""
        if model_id not in self.adapters:
            return LLMResponse(content="", error=f"No adapter for model: {model_id}")
        return self.adapters[model_id].chat(messages, **kwargs)
    
    async def achat(self, model_id: str, messages: list, **kwargs) -> LLMResponse:
        """统一异步聊天接口"""
        if model_id not in self.adapters:
            return LLMResponse(content="", error=f"No adapter for model: {model_id}")
        return await self.adapters[model_id].achat(messages, **kwargs)
    
    async def stream_chat(self, model_id: str, messages: list, **kwargs) -> AsyncIterator[str]:
        """统一流式聊天接口"""
        if model_id not in self.adapters:
            yield "Error: No adapter found"
            return
        async for chunk in self.adapters[model_id].stream_chat(messages, **kwargs):
            yield chunk
    
    def _save_model_pool(self):
        """保存模型池到文件"""
        try:
            path = Path(self.model_pool_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            
            data = {
                "model_list": [
                    {
                        "id": m.id,
                        "vendor": m.vendor,
                        "model_name": m.model_name,
                        "api_key": m.api_key,
                        "base_url": m.base_url,
                        "enable": m.enable,
                        "sort_index": m.sort_index
                    }
                    for m in self.models.values()
                ]
            }
            
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            logger.info("Model pool saved successfully")
        except Exception as e:
            logger.error(f"Failed to save model pool: {e}")
    
    def import_from_cc_switch(self, config_path: str) -> int:
        """从 CC-Switch 配置文件导入模型"""
        try:
            import yaml
            imported_count = 0
            
            with open(config_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            
            for provider_name, provider_data in data.get("providers", {}).items():
                models = provider_data.get("models", [])
                for idx, model_data in enumerate(models):
                    config = ModelConfig(
                        id=f"cc-{provider_name}-{idx}",
                        vendor=provider_name,
                        model_name=model_data.get("name", ""),
                        api_key=model_data.get("api_key", ""),
                        base_url=model_data.get("base_url", ""),
                        enable=True,
                        sort_index=len(self.models) + idx
                    )
                    self.add_model(config)
                    imported_count += 1
            
            return imported_count
        except Exception as e:
            logger.error(f"Failed to import from CC-Switch: {e}")
            return 0
    
    @staticmethod
    def count_tokens(text: str, model: str = "gpt-4") -> int:
        """估算 token 数量"""
        try:
            encoding = tiktoken.encoding_for_model(model)
            return len(encoding.encode(text))
        except Exception:
            # 粗略估算：中文约 2 字符/token，英文约 4 字符/token
            chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
            other_chars = len(text) - chinese_chars
            return int(chinese_chars / 2 + other_chars / 4)


# 全局网关实例
_gateway: Optional[ModelGateway] = None


def get_gateway(model_pool_path: str = "config/model_pool.json") -> ModelGateway:
    """获取模型网关单例"""
    global _gateway
    if _gateway is None:
        _gateway = ModelGateway(model_pool_path)
    return _gateway
