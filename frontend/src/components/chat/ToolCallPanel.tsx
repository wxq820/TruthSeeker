// ToolCallPanel - C8: 工具调用轨迹折叠面板
// 展示工具名、参数、三态状态、耗时、结果预览；多个调用按顺序排列。

import { useState } from 'react';
import { ChevronDown, ChevronRight, Loader2, CheckCircle2, XCircle, Wrench } from 'lucide-react';
import type { ToolCallRecord, ToolCallStatus } from '../../types';

interface ToolCallPanelProps {
  calls: ToolCallRecord[];
}

const STATUS_META: Record<ToolCallStatus, { label: string; icon: typeof CheckCircle2; cls: string }> = {
  running: { label: '执行中', icon: Loader2, cls: 'text-accent-orange' },
  success: { label: '成功', icon: CheckCircle2, cls: 'text-accent-green' },
  error: { label: '失败', icon: XCircle, cls: 'text-accent-red' },
};

export function ToolCallPanel({ calls }: ToolCallPanelProps) {
  const [expanded, setExpanded] = useState<string[]>([]);

  if (calls.length === 0) return null;

  const toggle = (id: string) => {
    setExpanded((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]);
  };

  return (
    <div className="mt-2 space-y-1" aria-label="工具调用轨迹">
      {calls.map((call) => {
        const meta = STATUS_META[call.status];
        const Icon = meta.icon;
        const isOpen = expanded.includes(call.tool_call_id);
        return (
          <div key={call.tool_call_id || call.tool_name} className="bg-dark-400/40 rounded-lg border border-dark-500 overflow-hidden">
            <button
              type="button"
              onClick={() => toggle(call.tool_call_id)}
              className="w-full flex items-center gap-2 px-2.5 py-1.5 text-left hover:bg-dark-400/60 transition-colors"
              aria-expanded={isOpen}
            >
              {isOpen ? <ChevronDown size={14} className="text-gray-400" /> : <ChevronRight size={14} className="text-gray-400" />}
              <Wrench size={13} className="text-gray-400" />
              <span className="text-xs font-medium text-gray-200">{call.tool_name}</span>
              <span className={`flex items-center gap-1 text-[11px] ${meta.cls}`}>
                <Icon size={12} className={call.status === 'running' ? 'animate-spin' : ''} />
                {meta.label}
              </span>
              {call.elapsed_ms > 0 && (
                <span className="ml-auto text-[11px] text-gray-500">{call.elapsed_ms}ms</span>
              )}
            </button>
            {isOpen && (
              <div className="px-3 py-2 pt-0 text-[11px] space-y-1.5 border-t border-dark-500/50">
                <div>
                  <span className="text-gray-500">参数：</span>
                  <code className="text-gray-300 break-all">
                    {JSON.stringify(call.arguments ?? {}, null, 0)}
                  </code>
                </div>
                <div>
                  <span className="text-gray-500">结果：</span>
                  <span className={call.status === 'error' ? 'text-accent-red' : 'text-gray-300 break-all'}>
                    {call.result_preview || (call.status === 'running' ? '等待返回…' : '（无输出）')}
                  </span>
                </div>
                {call.step !== undefined && (
                  <div className="text-gray-600">第 {call.step} 步</div>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
