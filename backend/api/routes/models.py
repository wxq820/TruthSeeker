"""
模型管理 API 路由
处理模型的添加、更新、删除、验证等操作
"""

import uuid
import json
import os
from typing import Optional, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

# 导入核心模块（使用相对路径）
# models.py is at TruthSeeker/backend/api/routes/models.py → need 4 dirname to reach TruthSeeker/
import sys
_project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

router = APIRouter()

# ============== 数据持久化 ==============

DATA_DIR = os.path.join(_project_root, "data")
MODELS_FILE = os.path.join(DATA_DIR, "models.json")


def _ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def _load_models() -> dict[str, dict]:
    _ensure_data_dir()
    if os.path.exists(MODELS_FILE):
        try:
            with open(MODELS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}
    return {}


def _save_models():
    _ensure_data_dir()
    with open(MODELS_FILE, "w", encoding="utf-8") as f:
        json.dump(models_storage, f, ensure_ascii=False, indent=2)


# ============== Pydantic Models ==============

class ModelCreate(BaseModel):
    """创建模型请求"""
    vendor: str
    model_name: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    enable: bool = True
    sort_index: int = 0
    display_name: Optional[str] = None


class ModelUpdate(BaseModel):
    """更新模型请求"""
    vendor: Optional[str] = None
    model_name: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    enable: Optional[bool] = None
    sort_index: Optional[int] = None
    display_name: Optional[str] = None


class ModelResponse(BaseModel):
    """模型响应"""
    id: str
    vendor: str
    model_name: str
    base_url: Optional[str] = None
    enable: bool
    sort_index: int
    display_name: Optional[str] = None


class ModelValidateRequest(BaseModel):
    """验证模型请求"""
    vendor: str
    model_name: str
    api_key: str
    base_url: Optional[str] = None


class ModelValidateResponse(BaseModel):
    """验证模型响应"""
    valid: bool
    message: str
    model_name: Optional[str] = None


# ============== 模型存储 ==============

models_storage: dict[str, dict] = {}


def _init_default_models():
    global models_storage
    models_storage = _load_models()
    if not models_storage:
        default_models = [
            {
                "id": "model_001",
                "vendor": "OpenAI",
                "model_name": "gpt-4o",
                "api_key": None,
                "base_url": "https://api.openai.com/v1",
                "enable": False,
                "sort_index": 1,
                "display_name": None
            },
            {
                "id": "model_002",
                "vendor": "Claude",
                "model_name": "claude-sonnet-4-20250514",
                "api_key": None,
                "base_url": "https://api.anthropic.com",
                "enable": False,
                "sort_index": 2,
                "display_name": None
            },
            {
                "id": "model_003",
                "vendor": "Dashscope",
                "model_name": "qwen-plus",
                "api_key": None,
                "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
                "enable": True,
                "sort_index": 3,
                "display_name": None
            },
            {
                "id": "model_004",
                "vendor": "Volcengine",
                "model_name": "doubao-pro-32k",
                "api_key": None,
                "base_url": "https://ark.cn-beijing.volces.com/api/v3",
                "enable": True,
                "sort_index": 4,
                "display_name": None
            },
            {
                "id": "model_005",
                "vendor": "DeepSeek",
                "model_name": "deepseek-chat",
                "api_key": None,
                "base_url": "https://api.deepseek.com/v1",
                "enable": False,
                "sort_index": 5,
                "display_name": None
            },
            {
                "id": "model_006",
                "vendor": "Groq",
                "model_name": "llama-3.3-70b-versatile",
                "api_key": None,
                "base_url": "https://api.groq.com/openai/v1",
                "enable": False,
                "sort_index": 6,
                "display_name": None
            }
        ]
        for model in default_models:
            models_storage[model["id"]] = model
        _save_models()


_init_default_models()


# ============== API 端点 ==============

@router.get("", response_model=List[ModelResponse])
async def list_models():
    """获取所有模型（按 sort_index 排序）"""
    return sorted(models_storage.values(), key=lambda m: (m.get("sort_index") or 0, m.get("id", "")))


@router.get("/enabled", response_model=List[ModelResponse])
async def list_enabled_models():
    """获取所有启用的模型"""
    return [m for m in models_storage.values() if m.get("enable", False)]


@router.get("/{model_id}", response_model=ModelResponse)
async def get_model(model_id: str):
    """获取单个模型"""
    if model_id not in models_storage:
        raise HTTPException(status_code=404, detail="Model not found")
    return models_storage[model_id]


@router.post("", response_model=ModelResponse)
async def create_model(model: ModelCreate):
    """添加新模型"""
    model_id = f"model_{uuid.uuid4().hex[:8]}"

    model_record = {
        "id": model_id,
        "vendor": model.vendor,
        "model_name": model.model_name,
        "api_key": model.api_key,
        "base_url": model.base_url,
        "enable": model.enable,
        "sort_index": model.sort_index,
        "display_name": model.display_name
    }

    models_storage[model_id] = model_record
    _save_models()
    return model_record


@router.put("/{model_id}", response_model=ModelResponse)
async def update_model(model_id: str, update: ModelUpdate):
    """更新模型配置"""
    if model_id not in models_storage:
        raise HTTPException(status_code=404, detail="Model not found")
    
    model = models_storage[model_id]
    
    # 更新非空字段
    if update.vendor is not None:
        model["vendor"] = update.vendor
    if update.model_name is not None:
        model["model_name"] = update.model_name
    if update.api_key is not None:
        model["api_key"] = update.api_key
    if update.base_url is not None:
        model["base_url"] = update.base_url
    if update.enable is not None:
        model["enable"] = update.enable
    if update.sort_index is not None:
        model["sort_index"] = update.sort_index
    if update.display_name is not None:
        model["display_name"] = update.display_name if update.display_name.strip() else None
    
    _save_models()
    return model


@router.delete("/{model_id}")
async def delete_model(model_id: str):
    """删除模型"""
    if model_id not in models_storage:
        raise HTTPException(status_code=404, detail="Model not found")
    
    del models_storage[model_id]
    _save_models()
    return {"success": True, "message": "Model deleted"}


@router.post("/reorder")
async def reorder_models(payload: dict):
    """
    原子化批量重排序:
    payload = { "order": [ {"id": "model_001", "sort_index": 1}, ... ] }
    在内存里一次性应用所有更改,然后一次性持久化,
    避免多个并发 PUT 导致的竞态。
    """
    order = payload.get("order", [])
    if not isinstance(order, list):
        raise HTTPException(status_code=400, detail="order must be a list")

    # 第一遍校验: 所有 id 必须存在
    for item in order:
        mid = item.get("id")
        if not mid or mid not in models_storage:
            raise HTTPException(status_code=404, detail=f"Model {mid} not found")

    # 第二遍: 应用
    for item in order:
        mid = item["id"]
        idx = item.get("sort_index")
        if idx is None:
            continue
        models_storage[mid]["sort_index"] = int(idx)

    _save_models()
    return sorted(models_storage.values(), key=lambda m: (m.get("sort_index") or 0, m.get("id", "")))


def _build_chat_endpoint(vendor: str, base_url: Optional[str]) -> tuple[Optional[str], bool]:
    """根据厂商和 base_url 拼出 chat completions 端点。

    返回 (url, is_openai_compat)：is_openai_compat 决定请求/响应格式。
    """
    vendor = vendor.lower()
    base = (base_url or "").rstrip("/")

    if vendor in ("anthropic", "claude"):
        if base and base not in ("https://api.anthropic.com",):
            # 中转站走 OpenAI 兼容格式
            if not base.endswith("/v1"):
                base += "/v1"
            return f"{base}/chat/completions", True
        return "https://api.anthropic.com/v1/messages", False

    if vendor in ("dashscope", "ali"):
        return "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions", True

    if vendor in ("volcengine", "douyin"):
        base = base or "https://ark.cn-beijing.volces.com/api/v3"
        return f"{base}/chat/completions", True

    # openai / deepseek / groq 及其他 OpenAI 兼容厂商
    if not base:
        base = "https://api.openai.com/v1"
    elif not base.endswith("/v1"):
        base += "/v1"
    return f"{base}/chat/completions", True


async def _real_validate(
    vendor: str, model_name: str, api_key: str, base_url: Optional[str]
) -> ModelValidateResponse:
    """真实调用一次最小请求（max_tokens=1）验证 key + base_url + 模型名"""
    import httpx

    url, is_openai_compat = _build_chat_endpoint(vendor, base_url)
    vendor_lower = vendor.lower()

    if is_openai_compat:
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": model_name,
            "messages": [{"role": "user", "content": "hi"}],
            "max_tokens": 1,
        }
    else:
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": model_name,
            "messages": [{"role": "user", "content": "hi"}],
            "max_tokens": 1,
        }

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(url, headers=headers, json=payload)

        if response.status_code == 200:
            return ModelValidateResponse(
                valid=True,
                message="API Key 验证成功",
                model_name=model_name,
            )

        detail = (response.text or "").strip()
        try:
            err = response.json().get("error", {})
            detail = err.get("message", "") if isinstance(err, dict) else str(err)
        except Exception:
            pass
        detail = (detail or response.text or f"HTTP {response.status_code}")[:200]

        if response.status_code in (401, 403):
            return ModelValidateResponse(valid=False, message=f"API Key 无效或无权限：{detail}", model_name=model_name)
        if response.status_code == 404:
            return ModelValidateResponse(valid=False, message=f"接口地址或模型不存在，请检查 Base URL 和模型名：{detail}", model_name=model_name)
        if response.status_code == 429:
            # 能触发限流说明 key 有效
            return ModelValidateResponse(valid=True, message="API Key 有效（当前触发限流）", model_name=model_name)
        return ModelValidateResponse(valid=False, message=f"验证失败（HTTP {response.status_code}）：{detail}", model_name=model_name)

    except httpx.TimeoutException:
        return ModelValidateResponse(valid=False, message="请求超时，请检查网络连接或 Base URL", model_name=model_name)
    except Exception as e:
        return ModelValidateResponse(valid=False, message=f"连接失败：{str(e)[:200]}", model_name=model_name)


@router.post("/validate", response_model=ModelValidateResponse)
async def validate_model(request: ModelValidateRequest):
    """验证模型配置：真实调用一次最小请求检查 Key / Base URL / 模型名"""
    if not request.api_key:
        return ModelValidateResponse(
            valid=False,
            message="API Key 不能为空"
        )

    return await _real_validate(
        request.vendor, request.model_name, request.api_key, request.base_url
    )


@router.post("/{model_id}/toggle")
async def toggle_model(model_id: str):
    """切换模型启用状态"""
    if model_id not in models_storage:
        raise HTTPException(status_code=404, detail="Model not found")
    
    model = models_storage[model_id]
    model["enable"] = not model["enable"]
    _save_models()
    
    return {
        "success": True,
        "model_id": model_id,
        "enable": model["enable"]
    }


@router.post("/import")
async def import_models_from_config():
    """从配置文件导入模型"""
    # TODO: 实现从 CC-Switch 配置导入
    return {
        "success": True,
        "message": "Import functionality not implemented yet"
    }


# ============== 获取厂商可用模型列表 ==============

class VendorModelsRequest(BaseModel):
    """获取厂商模型列表请求"""
    vendor: str
    api_key: str
    base_url: Optional[str] = None


class VendorModelsResponse(BaseModel):
    """获取厂商模型列表响应"""
    vendor: str
    models: List[str]
    success: bool
    error: Optional[str] = None


@router.post("/vendor-models", response_model=VendorModelsResponse)
async def get_vendor_models(request: VendorModelsRequest):
    """从各厂商 API 获取可用模型列表"""
    import httpx
    import logging
    _log = logging.getLogger("truthseeker.api.models.vendor")
    _log.error(f"[vendor-models] 请求收到: vendor='{request.vendor}', api_key={'有' if request.api_key else '无'}, base_url='{request.base_url}'")

    vendor = request.vendor.lower()
    api_key = request.api_key
    base_url = request.base_url

    # Known models for each vendor as fallback
    KNOWN_MODELS = {
        "openai": [
            "gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-4", "gpt-3.5-turbo",
            "o1-preview", "o1-mini", "o3-mini", "o4-mini",
            "chatgpt-4o-latest", "gpt-4.1", "gpt-4.1-mini", "gpt-4.1-nano"
        ],
        "anthropic": [
            "claude-opus-4-20250514",
            "claude-sonnet-4-20250514",
            "claude-3-5-sonnet-20241022",
            "claude-3-5-haiku-20241022",
            "claude-3-opus-20240229",
            "claude-3-sonnet-20240229",
            "claude-3-haiku-20240307"
        ],
        "dashscope": [
            "qwen-max", "qwen-plus", "qwen-turbo", "qwen-long",
            "qwen-coder-plus", "qwen-vl-plus", "qwen-vl-max",
            "qwen-math-plus", "qwen2.5-72b-instruct", "qwen2.5-32b-instruct",
            "qwen2.5-14b-instruct", "qwen2.5-7b-instruct"
        ],
        "volcengine": [
            "doubao-pro-32k", "doubao-pro-128k", "doubao-pro-256k",
            "doubao-lite-32k", "doubao-lite-128k",
            "doubao-o1-32k", "doubao-o1-preview-32k",
            "deepseek-r1-250120", "deepseek-v3-241226"
        ],
        "deepseek": [
            "deepseek-chat", "deepseek-coder", "deepseek-reasoner", "deepseek-v3"
        ],
        "groq": [
            "llama-3.3-70b-versatile", "llama-3.1-8b-instant",
            "llama-3.1-70b-versatile", "mixtral-8x7b-32768",
            "gemma2-9b-it", "whisper-large-v3"
        ],
    }

    NORMAL_VENDOR = {
        "openai": "OpenAI",
        "anthropic": "Claude",
        "claude": "Claude",
        "dashscope": "Dashscope",
        "ali": "Dashscope",
        "volcengine": "Volcengine",
        "douyin": "Volcengine",
        "deepseek": "DeepSeek",
        "groq": "Groq",
    }

    vendor_display = NORMAL_VENDOR.get(vendor, request.vendor)

    try:
        if vendor == "openai":
            # OpenAI models list
            base_url_stripped = base_url.rstrip('/') if base_url else ''
            is_custom_proxy = base_url_stripped and base_url_stripped != "https://api.openai.com"

            # 如果使用自定义中转站，尝试多个可能的端点
            if is_custom_proxy:
                endpoints = [
                    f"{base_url_stripped}/v1/models",
                    f"{base_url_stripped}/models",
                    f"{base_url_stripped}/api/models",
                ]
                headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
                _log.error(f"[DEBUG-VM] >>> Custom代理模式, 尝试端点: {endpoints}")

                for endpoint in endpoints:
                    try:
                        async with httpx.AsyncClient(timeout=15) as client:
                            response = await client.get(endpoint, headers=headers)
                            _log.error(f"[DEBUG-VM] 端点 {endpoint} -> {response.status_code}")
                            if response.status_code == 200:
                                data = response.json()
                                models = [m["id"] for m in data.get("data", [])]
                                _log.error(f"[DEBUG-VM] 成功获取 {len(models)} 个模型 from {endpoint}")
                                return VendorModelsResponse(vendor=vendor_display, models=models, success=True,
                                                           error=f"已获取 {len(models)} 个模型")
                    except Exception as e:
                        _log.error(f"[DEBUG-VM] 端点 {endpoint} 异常: {e}")
                        continue

                # 所有端点都失败
                return VendorModelsResponse(
                    vendor=vendor_display,
                    models=[],
                    success=False,
                    error="中转站模型列表端点均无法访问（可能被 Cloudflare 保护）。请手动输入模型名称"
                )
            else:
                # 官方 OpenAI
                url = f"{base_url or 'https://api.openai.com/v1'}/models"
                headers = {"Authorization": f"Bearer {api_key}"}
                _log.error(f"[DEBUG-VM] >>> OpenAI官方模式, url={url}")
                try:
                    async with httpx.AsyncClient(timeout=15) as client:
                        response = await client.get(url, headers=headers)
                        _log.error(f"[DEBUG-VM] 响应: {response.status_code}")
                        if response.status_code == 200:
                            data = response.json()
                            all_ids = [m["id"] for m in data.get("data", [])]
                            models = [m for m in all_ids if any(
                                kw in m.lower() for kw in ["gpt", "o1", "o3", "o4", "chatgpt"])]
                            if not models:
                                models = all_ids[:30]
                            return VendorModelsResponse(vendor=vendor_display, models=models, success=True,
                                                       error=f"已获取 {len(models)} 个模型")
                        else:
                            return VendorModelsResponse(
                                vendor=vendor_display,
                                models=KNOWN_MODELS["openai"],
                                success=True,
                                error=f"API 返回 {response.status_code}，已显示常用模型"
                            )
                except Exception as e:
                    _log.error(f"[DEBUG-VM] 异常: {e}")
                    return VendorModelsResponse(
                        vendor=vendor_display,
                        models=KNOWN_MODELS["openai"],
                        success=True,
                        error=f"连接失败，已显示常用模型"
                    )

        elif vendor in ("anthropic", "claude"):
            base_url_stripped = base_url.rstrip('/') if base_url else ''
            is_custom_proxy = base_url_stripped and base_url_stripped not in ("", "https://api.anthropic.com")

            if is_custom_proxy:
                endpoints = [
                    f"{base_url_stripped}/v1/models",
                    f"{base_url_stripped}/models",
                    f"{base_url_stripped}/api/models",
                ]
                headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
                _log.error(f"[DEBUG-VM] Anthropic自定义模式, 尝试端点: {endpoints}")

                for endpoint in endpoints:
                    try:
                        async with httpx.AsyncClient(timeout=15) as client:
                            response = await client.get(endpoint, headers=headers)
                            _log.error(f"[DEBUG-VM] Anthropic端点 {endpoint} -> {response.status_code}")
                            if response.status_code == 200:
                                data = response.json()
                                models = [m["id"] for m in data.get("data", [])]
                                _log.error(f"[DEBUG-VM] Anthropic成功获取 {len(models)} 个模型")
                                return VendorModelsResponse(vendor=vendor_display, models=models, success=True,
                                                           error=f"已获取 {len(models)} 个模型")
                    except Exception as e:
                        _log.error(f"[DEBUG-VM] Anthropic端点 {endpoint} 异常: {e}")
                        continue

                # 中转站失败，返回常用模型
                return VendorModelsResponse(vendor=vendor_display, models=KNOWN_MODELS["anthropic"],
                                           success=True, error="中转站模型列表获取失败，已显示常用模型")

            return VendorModelsResponse(vendor=vendor_display, models=KNOWN_MODELS["anthropic"],
                                       success=True, error="Anthropic 无公开模型列表，已显示常用模型")

        elif vendor in ("dashscope", "ali"):
            # 阿里通义千问
            url = "https://dashscope.aliyuncs.com/api/v1/models"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            try:
                async with httpx.AsyncClient(timeout=15) as client:
                    response = await client.get(url, headers=headers)
                    if response.status_code == 200:
                        data = response.json()
                        models = [m["id"] for m in data.get("data", [])]
                        if not models:
                            models = KNOWN_MODELS["dashscope"]
                            return VendorModelsResponse(vendor=vendor_display, models=models, success=True,
                                                       error="已显示常用模型")
                        return VendorModelsResponse(vendor=vendor_display, models=models, success=True,
                                                   error=f"已获取 {len(models)} 个模型")
                    else:
                        return VendorModelsResponse(vendor=vendor_display, models=KNOWN_MODELS["dashscope"],
                                                   success=True, error=f"API 返回 {response.status_code}，已显示常用模型")
            except Exception as e:
                return VendorModelsResponse(vendor=vendor_display, models=KNOWN_MODELS["dashscope"],
                                           success=True, error=f"网络错误 ({str(e)[:50]})，已显示常用模型")

        elif vendor in ("volcengine", "douyin"):
            # 火山引擎豆包
            url = f"{base_url or 'https://ark.cn-beijing.volces.com/api/v3'}/models"
            headers = {"Authorization": f"Bearer {api_key}"}
            try:
                async with httpx.AsyncClient(timeout=15) as client:
                    response = await client.get(url, headers=headers)
                    if response.status_code == 200:
                        data = response.json()
                        models = [m["id"] for m in data.get("data", [])]
                        if not models:
                            models = KNOWN_MODELS["volcengine"]
                            return VendorModelsResponse(vendor=vendor_display, models=models, success=True,
                                                       error="已显示常用模型")
                        return VendorModelsResponse(vendor=vendor_display, models=models, success=True,
                                                   error=f"已获取 {len(models)} 个模型")
                    else:
                        return VendorModelsResponse(vendor=vendor_display, models=KNOWN_MODELS["volcengine"],
                                                   success=True, error=f"API 返回 {response.status_code}，已显示常用模型")
            except Exception as e:
                return VendorModelsResponse(vendor=vendor_display, models=KNOWN_MODELS["volcengine"],
                                           success=True, error=f"网络错误 ({str(e)[:50]})，已显示常用模型")

        elif vendor == "deepseek":
            url = f"{base_url or 'https://api.deepseek.com/v1'}/models"
            headers = {"Authorization": f"Bearer {api_key}"}
            try:
                async with httpx.AsyncClient(timeout=15) as client:
                    response = await client.get(url, headers=headers)
                    if response.status_code == 200:
                        data = response.json()
                        models = [m["id"] for m in data.get("data", [])]
                        if not models:
                            models = KNOWN_MODELS["deepseek"]
                        return VendorModelsResponse(vendor=vendor_display, models=models, success=True,
                                                   error=f"已获取 {len(models)} 个模型")
                    else:
                        return VendorModelsResponse(vendor=vendor_display, models=KNOWN_MODELS["deepseek"],
                                                   success=True, error=f"API 返回 {response.status_code}，已显示常用模型")
            except Exception as e:
                return VendorModelsResponse(vendor=vendor_display, models=KNOWN_MODELS["deepseek"],
                                           success=True, error=f"网络错误 ({str(e)[:50]})，已显示常用模型")

        elif vendor == "groq":
            url = "https://api.groq.com/openai/v1/models"
            headers = {"Authorization": f"Bearer {api_key}"}
            try:
                async with httpx.AsyncClient(timeout=15) as client:
                    response = await client.get(url, headers=headers)
                    if response.status_code == 200:
                        data = response.json()
                        models = [m["id"] for m in data.get("data", [])]
                        if not models:
                            models = KNOWN_MODELS["groq"]
                        return VendorModelsResponse(vendor=vendor_display, models=models, success=True,
                                                   error=f"已获取 {len(models)} 个模型")
                    else:
                        return VendorModelsResponse(vendor=vendor_display, models=KNOWN_MODELS["groq"],
                                                   success=True, error=f"API 返回 {response.status_code}，已显示常用模型")
            except Exception as e:
                return VendorModelsResponse(vendor=vendor_display, models=KNOWN_MODELS["groq"],
                                           success=True, error=f"网络错误 ({str(e)[:50]})，已显示常用模型")

        elif vendor == "custom":
            # 自定义/中转站 - 尝试从用户提供的 base_url 获取
            # 尝试多个可能的端点和响应格式
            base = base_url.rstrip('/') if base_url else ''
            if not base:
                return VendorModelsResponse(vendor="自定义", models=[], success=True,
                                           error="请填写 API 端点地址来获取模型列表")

            endpoints = [
                f"{base}/models",
                f"{base}/v1/models",
                f"{base}/api/models",
            ]

            headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
            _log.error(f"[vendor-models] custom vendor: base={base}, api_key={'已提供' if api_key else '未提供'}, endpoints={endpoints}")

            # 尝试多个端点
            models = []
            tried_endpoints = []
            last_error = ""

            for endpoint in endpoints:
                tried_endpoints.append(endpoint)
                _log.error(f"[vendor-models] 尝试端点: {endpoint}")
                try:
                    async with httpx.AsyncClient(timeout=15) as client:
                        response = await client.get(endpoint, headers=headers)
                        _log.error(f"[vendor-models] {endpoint} -> {response.status_code}, body: {response.text[:300]}")
                        if response.status_code == 200:
                            data = response.json()
                            # 尝试多种响应格式
                            if "data" in data:
                                models = [m.get("id") or m.get("name") for m in data.get("data", []) if m.get("id") or m.get("name")]
                            elif "models" in data:
                                models = [m if isinstance(m, str) else (m.get("id") or m.get("name")) for m in data.get("models", [])]
                            elif "object" in data and data.get("object") == "list":
                                models = [m.get("id") or m.get("name") for m in data.get("data", []) if m.get("id") or m.get("name")]

                            if models:
                                _log.error(f"[vendor-models] 成功获取 {len(models)} 个模型")
                                return VendorModelsResponse(vendor="自定义", models=models, success=True,
                                                           error=f"已获取 {len(models)} 个模型（{endpoint}）")
                        else:
                            last_error = f"HTTP {response.status_code}"
                except httpx.TimeoutException:
                    last_error = "连接超时"
                    _log.error(f"[vendor-models] {endpoint} 超时")
                except Exception as e:
                    last_error = str(e)[:30]
                    _log.error(f"[vendor-models] {endpoint} 异常: {e}")

            # 所有端点都失败
            tried_str = "、".join([ep.replace(base, "") for ep in tried_endpoints])
            _log.error(f"[vendor-models] 所有端点失败: {last_error}")
            return VendorModelsResponse(vendor="自定义", models=[], success=False,
                                       error=f"端点 {tried_str} 均无法访问（{last_error}），请手动输入模型名称")

        else:
            return VendorModelsResponse(vendor=vendor_display, models=[], success=False,
                                       error=f"不支持的厂商: {vendor}")

    except Exception as e:
        # 顶层捕获 - 返回该厂商的常用模型
        fallback = KNOWN_MODELS.get(vendor, [])
        return VendorModelsResponse(
            vendor=vendor_display,
            models=fallback,
            success=len(fallback) > 0,
            error=str(e) if not fallback else f"已显示该厂商常用模型（{len(fallback)} 个）"
        )
