// GeneralSettings component - General application settings

import { useState } from 'react';
import { Save, RotateCcw } from 'lucide-react';

interface GeneralSettingsData {
  debateRounds: number;
  temperature: number;
  maxTokens: number;
  contextWindow: number;
  autoCompress: boolean;
  compressThreshold: number;
}

const DEFAULT_SETTINGS: GeneralSettingsData = {
  debateRounds: 3,
  temperature: 0.7,
  maxTokens: 2048,
  contextWindow: 150000,
  autoCompress: true,
  compressThreshold: 100000,
};

export function GeneralSettings() {
  const [settings, setSettings] = useState<GeneralSettingsData>(() => {
    const saved = localStorage.getItem('truthseeker_settings');
    return saved ? { ...DEFAULT_SETTINGS, ...JSON.parse(saved) } : DEFAULT_SETTINGS;
  });
  const [isSaved, setIsSaved] = useState(false);

  const handleSave = () => {
    localStorage.setItem('truthseeker_settings', JSON.stringify(settings));
    setIsSaved(true);
    setTimeout(() => setIsSaved(false), 2000);
  };

  const handleReset = () => {
    setSettings(DEFAULT_SETTINGS);
    localStorage.removeItem('truthseeker_settings');
  };

  const handleChange = <K extends keyof GeneralSettingsData>(
    key: K,
    value: GeneralSettingsData[K]
  ) => {
    setSettings((prev) => ({ ...prev, [key]: value }));
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <span className="text-sm text-gray-400">通用设置</span>
        <div className="flex items-center gap-2">
          {isSaved && (
            <span className="text-xs text-accent-green">已保存</span>
          )}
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

      {/* Debate Rounds */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <label className="text-sm text-gray-300">辩论轮数</label>
          <span className="text-xs text-gray-500">{settings.debateRounds} 轮</span>
        </div>
        <input
          type="range"
          min="1"
          max="10"
          value={settings.debateRounds}
          onChange={(e) => handleChange('debateRounds', Number(e.target.value))}
          className="w-full h-2 bg-dark-400 rounded-lg appearance-none cursor-pointer accent-primary"
        />
      </div>

      {/* Temperature */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <label className="text-sm text-gray-300">温度</label>
          <span className="text-xs text-gray-500">{settings.temperature.toFixed(1)}</span>
        </div>
        <input
          type="range"
          min="0"
          max="100"
          value={settings.temperature * 100}
          onChange={(e) => handleChange('temperature', Number(e.target.value) / 100)}
          className="w-full h-2 bg-dark-400 rounded-lg appearance-none cursor-pointer accent-primary"
        />
        <div className="flex justify-between text-[10px] text-gray-600 mt-1">
          <span>精确</span>
          <span>创意</span>
        </div>
      </div>

      {/* Max Tokens */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <label className="text-sm text-gray-300">最大 Tokens</label>
          <span className="text-xs text-gray-500">{settings.maxTokens}</span>
        </div>
        <input
          type="range"
          min="512"
          max="8192"
          step="256"
          value={settings.maxTokens}
          onChange={(e) => handleChange('maxTokens', Number(e.target.value))}
          className="w-full h-2 bg-dark-400 rounded-lg appearance-none cursor-pointer accent-primary"
        />
      </div>

      {/* Context Window */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <label className="text-sm text-gray-300">上下文窗口</label>
          <span className="text-xs text-gray-500">{settings.contextWindow.toLocaleString()}</span>
        </div>
        <input
          type="range"
          min="32000"
          max="200000"
          step="10000"
          value={settings.contextWindow}
          onChange={(e) => handleChange('contextWindow', Number(e.target.value))}
          className="w-full h-2 bg-dark-400 rounded-lg appearance-none cursor-pointer accent-primary"
        />
      </div>

      {/* Auto Compress */}
      <div className="flex items-center justify-between">
        <div>
          <label className="text-sm text-gray-300">自动压缩</label>
          <p className="text-xs text-gray-500 mt-0.5">上下文过长时自动压缩</p>
        </div>
        <button
          onClick={() => handleChange('autoCompress', !settings.autoCompress)}
          className={`w-10 h-6 rounded-full relative transition-colors ${
            settings.autoCompress ? 'bg-accent-green' : 'bg-dark-500'
          }`}
        >
          <span
            className={`absolute top-0.5 w-5 h-5 bg-white rounded-full transition-transform ${
              settings.autoCompress ? 'left-4.5' : 'left-0.5'
            }`}
          />
        </button>
      </div>

      {/* Compress Threshold */}
      {settings.autoCompress && (
        <div>
          <div className="flex items-center justify-between mb-2">
            <label className="text-sm text-gray-300">压缩阈值</label>
            <span className="text-xs text-gray-500">{settings.compressThreshold.toLocaleString()}</span>
          </div>
          <input
            type="range"
            min="50000"
            max="180000"
            step="10000"
            value={settings.compressThreshold}
            onChange={(e) => handleChange('compressThreshold', Number(e.target.value))}
            className="w-full h-2 bg-dark-400 rounded-lg appearance-none cursor-pointer accent-primary"
          />
        </div>
      )}
    </div>
  );
}
