// GeneralSettings component - General application settings

import { RotateCcw } from 'lucide-react';
import { useAppStore } from '../../store/appStore';

export function GeneralSettings() {
  const { debateRounds, setDebateRounds } = useAppStore();

  const handleReset = () => {
    setDebateRounds(3);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <span className="text-sm text-gray-400">通用设置</span>
        <button
          onClick={handleReset}
          className="p-1.5 rounded hover:bg-dark-400 text-gray-500 hover:text-gray-300 transition-colors"
          title="重置为默认值"
        >
          <RotateCcw size={14} />
        </button>
      </div>
      <p className="text-xs text-gray-600">改动即时生效，与右侧面板实时同步。</p>

      {/* Debate Rounds */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <label className="text-sm text-gray-300">辩论轮数</label>
          <span className="text-xs text-gray-500">{debateRounds} 轮</span>
        </div>
        <input
          type="range"
          min="1"
          max="10"
          value={debateRounds}
          onChange={(e) => setDebateRounds(Number(e.target.value))}
          className="w-full h-2 bg-dark-400 rounded-lg appearance-none cursor-pointer accent-primary"
        />
        <p className="text-xs text-gray-600 mt-1">
          每轮所有启用模型依次发言，最后一轮结束后自动生成终审报告。
        </p>
      </div>
    </div>
  );
}
