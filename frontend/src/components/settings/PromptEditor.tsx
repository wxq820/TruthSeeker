// PromptEditor component - Edit role prompt templates

import { useState, useEffect } from 'react';
import { Save, RotateCcw, Copy, Loader2 } from 'lucide-react';
import { promptApi, type Prompt } from '../../lib/api';

export function PromptEditor() {
  const [prompts, setPrompts] = useState<Record<string, string>>({});
  const [activeTab, setActiveTab] = useState('initiator');
  const [isSaved, setIsSaved] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  // Load prompts from backend
  useEffect(() => {
    promptApi.list().then((data) => {
      const promptMap: Record<string, string> = {};
      data.forEach((p: Prompt) => {
        promptMap[p.role] = p.prompt_template;
      });
      setPrompts(promptMap);
      setIsLoading(false);
    }).catch((err) => {
      console.error('Failed to load prompts:', err);
      setError('加载失败');
      setIsLoading(false);
    });
  }, []);

  const handleSave = async () => {
    try {
      // Update each prompt via API
      for (const [role, template] of Object.entries(prompts)) {
        await promptApi.update(role, { prompt_template: template });
      }
      setIsSaved(true);
      setTimeout(() => setIsSaved(false), 2000);
    } catch (err) {
      console.error('Failed to save prompts:', err);
      setError('保存失败');
    }
  };

  const handleReset = async () => {
    try {
      // Delete all existing prompts to reset
      const data = await promptApi.list();
      for (const p of data) {
        await promptApi.delete(p.id);
      }
      // Reload to get default prompts
      const refreshed = await promptApi.list();
      const promptMap: Record<string, string> = {};
      refreshed.forEach((p: Prompt) => {
        promptMap[p.role] = p.prompt_template;
      });
      setPrompts(promptMap);
    } catch (err) {
      console.error('Failed to reset prompts:', err);
      setError('重置失败');
    }
  };

  const handleCopy = () => {
    const content = prompts[activeTab] || '';
    navigator.clipboard.writeText(content);
  };

  const handleChange = (value: string) => {
    setPrompts((prev) => ({ ...prev, [activeTab]: value }));
  };

  const tabs = [
    { key: 'initiator', label: '立论者' },
    { key: 'evolver', label: '辩驳者' },
    { key: 'validator', label: '终审者' },
    { key: 'compressor', label: '压缩器' },
  ];

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 size={24} className="animate-spin text-gray-500" />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {error && (
        <div className="p-3 bg-accent-red/10 border border-accent-red/30 rounded-lg text-sm text-accent-red">
          {error}
        </div>
      )}

      <div className="flex items-center justify-between">
        <span className="text-sm text-gray-400">Prompt 模板</span>
        <div className="flex items-center gap-2">
          {isSaved && (
            <span className="text-xs text-accent-green">已保存</span>
          )}
          <button
            onClick={handleCopy}
            className="p-1.5 rounded hover:bg-dark-400 text-gray-500 hover:text-gray-300 transition-colors"
            title="复制"
          >
            <Copy size={14} />
          </button>
          <button
            onClick={handleReset}
            className="p-1.5 rounded hover:bg-dark-400 text-gray-500 hover:text-gray-300 transition-colors"
            title="重置"
          >
            <RotateCcw size={14} />
          </button>
          <button
            onClick={handleSave}
            className="flex items-center gap-1 px-2 py-1 rounded bg-primary/20 text-primary hover:bg-primary/30 transition-colors"
          >
            <Save size={14} />
            <span className="text-xs">保存</span>
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-dark-300 p-1 rounded-lg">
        {tabs.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`flex-1 px-3 py-1.5 rounded-md text-xs transition-colors ${
              activeTab === tab.key
                ? 'bg-dark-500 text-gray-200'
                : 'text-gray-500 hover:text-gray-300'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Editor */}
      <textarea
        value={prompts[activeTab] || ''}
        onChange={(e) => handleChange(e.target.value)}
        className="w-full h-64 bg-dark-300 border border-dark-500 rounded-lg p-3 text-sm text-gray-200 placeholder-gray-500 focus:border-primary focus:outline-none resize-none font-mono"
        spellCheck={false}
      />

      {/* Variables Help */}
      <div className="text-xs text-gray-500">
        <p className="mb-1">可用变量：</p>
        <div className="flex flex-wrap gap-2">
          <code className="px-1.5 py-0.5 bg-dark-300 rounded">{'{requirement}'}</code>
          <code className="px-1.5 py-0.5 bg-dark-300 rounded">{'{previous_response}'}</code>
          <code className="px-1.5 py-0.5 bg-dark-300 rounded">{'{debate_summary}'}</code>
          <code className="px-1.5 py-0.5 bg-dark-300 rounded">{'{conversation}'}</code>
        </div>
      </div>
    </div>
  );
}
