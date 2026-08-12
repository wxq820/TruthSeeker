// Model configuration modal

import { useState, useEffect } from 'react';
import { X, RefreshCw, Check, Loader2, Eye, EyeOff, Image } from 'lucide-react';
import { modelApi } from '../../lib/api';
import { LogoSettings } from './LogoSettings';
import type { Model } from '../../types';

// 常用模型列表 - 按厂商分类
const KNOWN_MODELS: Record<string, string[]> = {
  OpenAI: [
    "gpt-4o", "gpt-4o-mini", "gpt-4o-max", "gpt-4-turbo", "gpt-4",
    "o1", "o1-mini", "o1-pro", "o3", "o3-mini", "o4-mini",
    "chatgpt-4o-latest", "gpt-4.5", "gpt-4.1", "gpt-4.1-mini", "gpt-4.1-nano"
  ],
  Claude: [
    "claude-opus-4-20250514", "claude-sonnet-4-20250514",
    "claude-3-5-sonnet-20241022", "claude-3-5-haiku-20241022",
    "claude-3-opus-20240229", "claude-3-sonnet-20240229", "claude-3-haiku-20240307"
  ],
  Dashscope: [
    "qwen-plus", "qwen-max", "qwen-turbo", "qwen-long",
    "qwen-coder-plus", "qwen-coder-turbo", "qwen-vl-plus", "qwen-vl-max",
    "qwen-math-plus", "qwen-math-turbo",
    "qwen2.5-72b-instruct", "qwen2.5-32b-instruct", "qwen2.5-14b-instruct", "qwen2.5-7b-instruct"
  ],
  Volcengine: [
    "doubao-pro-32k", "doubao-pro-128k", "doubao-pro-256k",
    "doubao-lite-32k", "doubao-lite-128k",
    "doubao-o1-32k", "doubao-o1-preview-32k",
    "deepseek-r1-250120", "deepseek-v3-241226"
  ],
  DeepSeek: [
    "deepseek-chat", "deepseek-coder", "deepseek-reasoner", "deepseek-v3"
  ],
  Groq: [
    "llama-3.3-70b-versatile", "llama-3.1-8b-instant",
    "llama-3.1-70b-versatile", "mixtral-8x7b-32768",
    "gemma2-9b-it", "whisper-large-v3"
  ],
};

interface ModelConfigModalProps {
  model: Model | null;
  isOpen: boolean;
  onClose: () => void;
  onSave: () => void;
}

export function ModelConfigModal({ model, isOpen, onClose, onSave }: ModelConfigModalProps) {
  const [vendor, setVendor] = useState('');
  const [modelName, setModelName] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [apiKey, setApiKey] = useState('');
  const [baseUrl, setBaseUrl] = useState('');
  const [availableModels, setAvailableModels] = useState<string[]>([]);
  const [isLoadingModels, setIsLoadingModels] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [showApiKey, setShowApiKey] = useState(false);

  // Supported vendors
  const vendors = [
    { value: 'OpenAI', label: 'OpenAI', defaultUrl: 'https://api.openai.com/v1' },
    { value: 'Claude', label: 'Claude (Anthropic)', defaultUrl: 'https://api.anthropic.com' },
    { value: 'Dashscope', label: '阿里通义千问', defaultUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1' },
    { value: 'Volcengine', label: '火山引擎豆包', defaultUrl: 'https://ark.cn-beijing.volces.com/api/v3' },
    { value: 'DeepSeek', label: 'DeepSeek', defaultUrl: 'https://api.deepseek.com/v1' },
    { value: 'Groq', label: 'Groq', defaultUrl: 'https://api.groq.com/openai/v1' },
    { value: 'Custom', label: '自定义（代理/中转站）', defaultUrl: '' },
  ];

  // 重置表单 - 当 model 变为 null 时（添加新模型）重置所有字段
  useEffect(() => {
    if (!model) {
      setVendor('');
      setModelName('');
      setDisplayName('');
      setApiKey('');
      setBaseUrl('');
      setAvailableModels([]);
      setError('');
      setSuccess('');
    }
  }, [model]);

  // 加载模型数据 - 当编辑现有模型时
  useEffect(() => {
    if (model) {
      setVendor(model.vendor);
      setModelName(model.model_name);
      setDisplayName(model.display_name || '');
      setApiKey(model.api_key || '');
      setBaseUrl(model.base_url || '');
      setAvailableModels([]);
      setError('');
      setSuccess('');
    }
  }, [model]);

  // 当选择厂商时，自动显示常用模型列表
  const handleVendorChange = (newVendor: string) => {
    setVendor(newVendor);
    setError('');
    setSuccess('');

    // 自动显示该厂商的常用模型
    const known = KNOWN_MODELS[newVendor];
    if (known) {
      setAvailableModels(known);
    } else {
      setAvailableModels([]);
    }

    // Auto-fill base URL
    const vendorConfig = vendors.find(v => v.value === newVendor);
    if (vendorConfig) {
      setBaseUrl(vendorConfig.defaultUrl);
    }
  };

  // 从 API 获取模型列表
  const fetchAvailableModels = async () => {
    if (!vendor) {
      setError('请先选择厂商');
      return;
    }

    setIsLoadingModels(true);
    setError('');
    setSuccess('');

    try {
      const vendorConfig = vendors.find(v => v.value === vendor);
      const url = baseUrl || vendorConfig?.defaultUrl || '';

      if (!apiKey) {
        // 没有 API Key，只显示常用模型
        const known = KNOWN_MODELS[vendor];
        if (known) {
          setAvailableModels(known);
          setSuccess('已显示常用模型（需 API Key 才能获取完整列表）');
        } else {
          setError('请先输入 API Key');
        }
        setIsLoadingModels(false);
        return;
      }

      const response = await modelApi.getVendorModels({
        vendor,
        api_key: apiKey,
        base_url: url || undefined,
      });

      if (response.success) {
        setAvailableModels(response.models);
        if (response.error) {
          setSuccess(response.error);
        }
        if (response.models.length === 0) {
          setError('未获取到模型列表，请从下方选择或手动输入');
        }
      } else {
        // API 失败，尝试显示常用模型
        const known = KNOWN_MODELS[vendor];
        if (known) {
          setAvailableModels(known);
          setSuccess('API 获取失败，已显示常用模型');
        }
        setError(response.error || '获取模型列表失败');
      }
    } catch (err) {
      // 失败时显示常用模型
      const known = KNOWN_MODELS[vendor];
      if (known) {
        setAvailableModels(known);
        setSuccess('连接失败，已显示常用模型');
      }
      setError('获取模型列表失败: ' + (err instanceof Error ? err.message : 'Unknown error'));
    } finally {
      setIsLoadingModels(false);
    }
  };

  const handleSave = async () => {
    if (!vendor || !modelName) {
      setError('请填写厂商和模型名称');
      return;
    }

    setIsSaving(true);
    setError('');
    setSuccess('');

    try {
      const payload = model?.id
        ? { vendor, model_name: modelName, display_name: displayName || undefined, api_key: apiKey || undefined, base_url: baseUrl || undefined }
        : { vendor, model_name: modelName, display_name: displayName || undefined, api_key: apiKey || undefined, base_url: baseUrl || undefined, enable: true, sort_index: 0 };
      if (model?.id) {
        // Update existing model
        await modelApi.update(model.id, {
          vendor,
          model_name: modelName,
          display_name: displayName || undefined,
          api_key: apiKey || undefined,
          base_url: baseUrl || undefined,
        });
      } else {
        // Create new model
        await modelApi.create({
          vendor,
          model_name: modelName,
          display_name: displayName || undefined,
          api_key: apiKey || undefined,
          base_url: baseUrl || undefined,
          enable: true,
          sort_index: 0,
        });
      }
      setSuccess('保存成功');
      setTimeout(() => {
        onSave();
        onClose();
      }, 500);
    } catch (err) {
      setError('保存失败: ' + (err instanceof Error ? err.message : 'Unknown error'));
    } finally {
      setIsSaving(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />

      {/* Modal */}
      <div className="relative bg-dark-200 border border-dark-500 rounded-xl shadow-2xl w-full max-w-lg mx-4 max-h-[90vh] overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-dark-500">
          <h2 className="text-lg font-semibold text-gray-100">
            {model?.id ? '编辑模型配置' : '添加模型'}
          </h2>
          <button
            onClick={onClose}
            className="p-1 rounded-lg hover:bg-dark-500 text-gray-400 hover:text-gray-200 transition-colors"
          >
            <X size={20} />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-4 overflow-y-auto max-h-[calc(90vh-140px)]">
          {/* Error/Success messages */}
          {error && (
            <div className="p-3 bg-accent-red/10 border border-accent-red/30 rounded-lg text-sm text-accent-red">
              {error}
            </div>
          )}
          {success && (
            <div className="p-3 bg-accent-green/10 border border-accent-green/30 rounded-lg text-sm text-accent-green flex items-center gap-2">
              <Check size={16} />
              {success}
            </div>
          )}

          {/* Vendor */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-2">
              厂商
            </label>
            <select
              value={vendor}
              onChange={(e) => handleVendorChange(e.target.value)}
              className="w-full px-3 py-2 bg-dark-300 border border-dark-500 rounded-lg text-gray-200 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary"
            >
              <option value="">选择厂商</option>
              {vendors.map((v) => (
                <option key={v.value} value={v.value}>
                  {v.label}
                </option>
              ))}
            </select>
          </div>

          {/* Display Name */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-2">
              自定义名称 <span className="text-xs text-gray-500">(选填，用于区分同名模型)</span>
            </label>
            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="例如: 我的Claude, 备用GPT4"
              className="w-full px-3 py-2 bg-dark-300 border border-dark-500 rounded-lg text-gray-200 placeholder-gray-500 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary"
            />
          </div>

          {/* Model Name */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-2">
              模型名称
            </label>
            <div className="relative">
              <input
                type="text"
                value={modelName}
                onChange={(e) => setModelName(e.target.value)}
                placeholder="例如: gpt-4o, claude-sonnet-4-20250514"
                className="w-full px-3 py-2 pr-20 bg-dark-300 border border-dark-500 rounded-lg text-gray-200 placeholder-gray-500 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary"
              />
              <button
                type="button"
                onClick={fetchAvailableModels}
                disabled={!vendor || !apiKey || isLoadingModels}
                className="absolute right-2 top-1/2 -translate-y-1/2 px-2 py-1 text-xs bg-primary/20 text-primary rounded hover:bg-primary/30 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-1"
              >
                {isLoadingModels ? (
                  <>
                    <Loader2 size={12} className="animate-spin" />
                    获取中
                  </>
                ) : (
                  <>
                    <RefreshCw size={12} />
                    获取模型
                  </>
                )}
              </button>
            </div>
            {availableModels.length > 0 && (
              <div className="mt-2 p-3 bg-dark-300 border border-dark-500 rounded-lg max-h-40 overflow-y-auto">
                <p className="text-xs text-gray-400 mb-2">可用模型（点击选择）：</p>
                <div className="flex flex-wrap gap-1">
                  {availableModels.map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => setModelName(m)}
                      className={`px-2 py-1 text-xs rounded transition-colors ${
                        modelName === m
                          ? 'bg-primary text-white'
                          : 'bg-dark-500 text-gray-300 hover:bg-dark-400'
                      }`}
                    >
                      {m}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* API Key */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-2">
              API Key
            </label>
            <div className="relative">
              <input
                type={showApiKey ? "text" : "password"}
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="输入 API Key（可选）"
                className="w-full px-3 py-2 pr-10 bg-dark-300 border border-dark-500 rounded-lg text-gray-200 placeholder-gray-500 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary"
              />
              <button
                type="button"
                onClick={() => setShowApiKey(!showApiKey)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-200 transition-colors"
                title={showApiKey ? "隐藏 API Key" : "显示 API Key"}
              >
                {showApiKey ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </div>

          {/* Base URL */}
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-2">
              API 端点
            </label>
            <input
              type="text"
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="API 端点地址（可选）"
              className="w-full px-3 py-2 bg-dark-300 border border-dark-500 rounded-lg text-gray-200 placeholder-gray-500 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary"
            />
          </div>

          {/* Logo 设置 */}
          {vendor && (
            <div className="pt-2 border-t border-dark-500">
              <LogoSettings vendor={vendor} />
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-dark-500">
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm text-gray-300 hover:text-white transition-colors"
          >
            取消
          </button>
          <button
            onClick={handleSave}
            disabled={isSaving || !vendor || !modelName}
            className="px-4 py-2 bg-primary text-white text-sm font-medium rounded-lg hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
          >
            {isSaving ? (
              <>
                <Loader2 size={16} className="animate-spin" />
                保存中...
              </>
            ) : (
              <>
                <Check size={16} />
                保存
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
