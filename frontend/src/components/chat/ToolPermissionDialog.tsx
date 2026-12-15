// C6: ToolPermissionDialog — mutating 工具调用的用户确认弹窗
// Agent 循环会阻塞等待用户决定；点击后 POST 唤醒循环。

import { useState } from 'react';
import { ShieldAlert, Check, X } from 'lucide-react';
import { useAppStore } from '../../store/appStore';
import { taskApi } from '../../lib/api';

export function ToolPermissionDialog() {
  const { toolPermissionRequest, setToolPermissionRequest } = useAppStore();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState('');

  if (!toolPermissionRequest) return null;

  const req = toolPermissionRequest;

  const decide = async (approved: boolean) => {
    const taskId = useAppStore.getState().taskStatus?.task_id;
    if (!taskId || isSubmitting) return;
    setIsSubmitting(true);
    setError('');
    try {
      await taskApi.decideToolPermission(taskId, req.request_id, approved);
      setToolPermissionRequest(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : '确认请求失败');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
      <div className="w-full max-w-lg mx-4 bg-dark-300 rounded-xl border border-accent-orange/50 shadow-2xl">
        <div className="flex items-center gap-3 px-5 py-4 border-b border-dark-500">
          <ShieldAlert className="w-5 h-5 text-accent-orange" />
          <div>
            <h3 className="text-base font-semibold text-gray-100">工具调用权限确认</h3>
            <p className="text-xs text-gray-400">模型请求执行一个写操作，请确认是否允许</p>
          </div>
        </div>

        <div className="px-5 py-4 space-y-3">
          <div className="flex items-center justify-between text-sm">
            <span className="text-gray-400">工具</span>
            <code className="px-2 py-1 bg-dark-400 rounded text-accent-orange">{req.tool_name}</code>
          </div>
          <div className="text-sm">
            <span className="text-gray-400">参数：</span>
            <pre className="mt-1 p-3 bg-dark-400 rounded text-xs text-gray-200 overflow-x-auto">
              {JSON.stringify(req.arguments, null, 2)}
            </pre>
          </div>
          {error && <p className="text-sm text-accent-red">{error}</p>}
          <p className="text-xs text-gray-500">拒绝后辩论会继续，该操作不会执行。</p>
        </div>

        <div className="flex justify-end gap-3 px-5 py-4 border-t border-dark-500">
          <button
            onClick={() => decide(false)}
            disabled={isSubmitting}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-dark-400 text-gray-200 hover:bg-dark-500 disabled:opacity-50"
          >
            <X className="w-4 h-4" /> 拒绝
          </button>
          <button
            onClick={() => decide(true)}
            disabled={isSubmitting}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-primary text-white hover:bg-primary/90 disabled:opacity-50"
          >
            <Check className="w-4 h-4" /> 允许执行
          </button>
        </div>
      </div>
    </div>
  );
}
