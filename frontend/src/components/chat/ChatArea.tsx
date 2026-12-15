// ChatArea component - Chat messages display

import { useEffect, useRef } from 'react';
import { useAppStore } from '../../store/appStore';
import { ChatBubble } from './ChatBubble';
import { InterventionButtons } from './InterventionButtons';
import { ToolPermissionDialog } from './ToolPermissionDialog';

export function ChatArea() {
  const { chatMessages, taskStatus } = useAppStore();
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // 自动滚动到底部
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatMessages]);

  const isWaitingUser = taskStatus?.state === 'WAITING_USER';
  const isGenerating = taskStatus?.state === 'MODEL_GENERATING';
  const isFinished = taskStatus?.state === 'ALL_FINISH';
  const isError = taskStatus?.state === 'ERROR';

  return (
    <div className="max-w-4xl mx-auto p-4">
      {/* Progress Info（冻结悬浮：滚动查看历史消息时固定在顶部） */}
      {taskStatus && (
        <div className="sticky top-0 z-10 -mx-4 px-4 pt-2 pb-3 bg-dark-200/95 backdrop-blur-sm">
          <div className="p-3 bg-dark-300 rounded-lg border border-dark-500">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-300">
              状态: 
              <span className={`ml-2 font-medium ${
                isWaitingUser ? 'text-accent-orange' :
                isGenerating ? 'text-primary' :
                isFinished ? 'text-accent-green' :
                isError ? 'text-accent-red' :
                'text-gray-400'
              }`}>
                {
                  isWaitingUser ? '等待干预' :
                  isGenerating ? '生成中' :
                  isFinished ? '完成' :
                  isError ? '错误' :
                  taskStatus.state
                }
              </span>
            </span>
            <span className="text-sm text-gray-400">
              第 {taskStatus.current_round} / {taskStatus.target_rounds} 轮
            </span>
          </div>
          {/* Progress bar */}
          <div className="w-full h-1.5 bg-dark-400 rounded-full overflow-hidden">
            <div
              className={`h-full transition-all duration-300 ${
                isFinished ? 'bg-accent-green' : 'bg-primary'
              }`}
              style={{ width: `${taskStatus.progress_percent}%` }}
            />
          </div>
          </div>
        </div>
      )}

      {/* Messages */}
      <div className="space-y-4">
        {chatMessages.map((message) => (
          <ChatBubble key={message.id} message={message} />
        ))}
        <div ref={messagesEndRef} />
      </div>

      {/* Intervention Buttons */}
      {isWaitingUser && <InterventionButtons />}

      {/* C6: Tool Permission Dialog */}
      <ToolPermissionDialog />
    </div>
  );
}
