// InterventionButtons component - Buttons for user intervention

import { useState } from 'react';
import { Play, Edit3, Square } from 'lucide-react';
import { useAppStore } from '../../store/appStore';
import { taskApi } from '../../lib/api';

export function InterventionButtons() {
  const [isLoading, setIsLoading] = useState(false);
  const [showModifyInput, setShowModifyInput] = useState(false);
  const [modifyContent, setModifyContent] = useState('');
  const { taskStatus } = useAppStore();

  const handleContinue = async () => {
    if (!taskStatus || isLoading) return;
    setIsLoading(true);
    try {
      await taskApi.interrupt(taskStatus.task_id, { action: 'CONTINUE' });
    } catch (error) {
      console.error('Failed to continue:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const handleModify = async () => {
    if (!taskStatus || !modifyContent.trim() || isLoading) return;
    setIsLoading(true);
    try {
      await taskApi.interrupt(taskStatus.task_id, {
        action: 'MODIFY',
        content: modifyContent,
      });
      setModifyContent('');
      setShowModifyInput(false);
    } catch (error) {
      console.error('Failed to modify:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const handleStop = async () => {
    if (!taskStatus || isLoading) return;
    setIsLoading(true);
    try {
      await taskApi.interrupt(taskStatus.task_id, { action: 'STOP' });
    } catch (error) {
      console.error('Failed to stop:', error);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="mt-6 p-4 bg-dark-300 rounded-lg border border-dark-500">
      <p className="text-sm text-gray-400 mb-3">当前轮次已完成，请选择操作：</p>

      {showModifyInput ? (
        <div className="space-y-3">
          <textarea
            value={modifyContent}
            onChange={(e) => setModifyContent(e.target.value)}
            placeholder="输入你的修改意见..."
            className="w-full bg-dark-400 border border-dark-500 rounded-lg p-3 text-sm text-gray-200 placeholder-gray-500 focus:border-primary focus:outline-none resize-none"
            rows={3}
          />
          <div className="flex gap-2">
            <button
              onClick={() => setShowModifyInput(false)}
              className="px-4 py-2 text-sm text-gray-400 hover:text-gray-200 transition-colors"
            >
              取消
            </button>
            <button
              onClick={handleModify}
              disabled={!modifyContent.trim() || isLoading}
              className="flex-1 px-4 py-2 bg-accent-purple text-white rounded-lg hover:bg-accent-purple/80 disabled:opacity-50 disabled:cursor-not-allowed transition-colors text-sm"
            >
              {isLoading ? '提交中...' : '确认修改'}
            </button>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap gap-3">
          <button
            onClick={handleContinue}
            disabled={isLoading}
            className="flex items-center gap-2 px-4 py-2 bg-accent-green text-white rounded-lg hover:bg-accent-green/80 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            <Play size={16} />
            继续
          </button>
          <button
            onClick={() => setShowModifyInput(true)}
            disabled={isLoading}
            className="flex items-center gap-2 px-4 py-2 bg-accent-purple text-white rounded-lg hover:bg-accent-purple/80 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            <Edit3 size={16} />
            修改
          </button>
          <button
            onClick={handleStop}
            disabled={isLoading}
            className="flex items-center gap-2 px-4 py-2 bg-accent-red text-white rounded-lg hover:bg-accent-red/80 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            <Square size={16} />
            停止
          </button>
        </div>
      )}
    </div>
  );
}
