// BottomInput component - Input area at the bottom

import { useState, useEffect, useMemo, useRef } from 'react';
import { Send, Plus } from 'lucide-react';
import { useAppStore } from '../../store/appStore';
import { taskApi, conversationApi } from '../../lib/api';
import { debateWs, onModelResponse, onStateChange, onStreaming, onToolPermissionRequest, onToolCall } from '../../lib/websocket';
import type { AppState } from '../../types';

export function BottomInput() {
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const {
    addMessage,
    updateMessage,
    setTaskStatus,
    currentConversationId,
    modelQueue,
    debateRounds,
    createConversation,
    selectConversation,
    markConversationUsed,
    updateConversation,
    inputTemplate,
    setInputTemplate,
  } = useAppStore();

  // 监听 inputTemplate 变化，初始化输入框
  useEffect(() => {
    if (inputTemplate) {
      setInput(inputTemplate);
      setInputTemplate('');
    }
  }, [inputTemplate, setInputTemplate]);

  // 当前任务 ID（用于在回调中引用）
  const currentTaskIdRef = useRef<string | null>(null);

  // 清理函数引用
  const cleanupRef = useMemo(() => ({
    stateUnsub: null as (() => void) | null,
    streamUnsub: null as (() => void) | null,
    responseUnsub: null as (() => void) | null,
    roundUnsub: null as (() => void) | null,
    permissionUnsub: null as (() => void) | null,
    toolCallUnsub: null as (() => void) | null,
  }), []);

  const enabledModels = modelQueue.filter((m) => m.enable);

  // 组件卸载时断开连接
  useEffect(() => {
    return () => {
      if (cleanupRef.stateUnsub) cleanupRef.stateUnsub();
      if (cleanupRef.streamUnsub) cleanupRef.streamUnsub();
      if (cleanupRef.responseUnsub) cleanupRef.responseUnsub();
      if (cleanupRef.roundUnsub) cleanupRef.roundUnsub();
      if (cleanupRef.permissionUnsub) cleanupRef.permissionUnsub();
      if (cleanupRef.toolCallUnsub) cleanupRef.toolCallUnsub();
      debateWs.disconnect();
    };
  }, [cleanupRef]);

  const handleSubmit = async () => {
    if (!input.trim() || isLoading) return;

    // 清理之前的订阅和定时器
    if (cleanupRef.stateUnsub) cleanupRef.stateUnsub();
    if (cleanupRef.streamUnsub) cleanupRef.streamUnsub();
    if (cleanupRef.responseUnsub) cleanupRef.responseUnsub();
    if (cleanupRef.roundUnsub) cleanupRef.roundUnsub();
    if (cleanupRef.permissionUnsub) cleanupRef.permissionUnsub();
    if (cleanupRef.toolCallUnsub) cleanupRef.toolCallUnsub();

    const text = input.trim();
    setInput('');
    setIsLoading(true);
    currentTaskIdRef.current = null;

    try {
      // 确保有对话 ID
      let convId = currentConversationId;
      if (!convId) {
        const title = text.slice(0, 30) + (text.length > 30 ? '...' : '');
        convId = await createConversation(title, text.slice(0, 50));
        selectConversation(convId);
      }

      // 记录用户消息
      addMessage({ type: 'user', content: text });
      markConversationUsed();
      conversationApi.sendMessage({
        conversation_id: convId,
        role: 'user',
        content: text,
        sender: 'user',
      }).catch(console.error);

      // 首条消息后异步生成更好的对话标题（失败静默保留截断标题）
      conversationApi.autoTitle(convId)
        .then((res) => {
          if (res.updated) updateConversation(convId, { title: res.title });
        })
        .catch(() => {});

      const targetRounds = debateRounds;

      // 创建任务
      const { task_id } = await taskApi.create({
        requirement: text,
        target_rounds: targetRounds,
        model_ids: enabledModels.map((m) => m.id),
      });
      currentTaskIdRef.current = task_id;

      // 初始化任务状态
      setTaskStatus({
        task_id,
        state: 'MODEL_GENERATING',
        current_round: 0,
        current_model_index: 0,
        target_rounds: targetRounds,
        total_models: enabledModels.length,
        progress_percent: 0,
      });

      // 添加生成中的指示器
      addMessage({ type: 'generating', content: '正在思考...', role: 'ai' });

      // 先注册订阅,再连接 WebSocket,最后启动任务
      cleanupRef.streamUnsub = onStreaming((content: string, _taskId: string, vendor?: string, modelName?: string) => {
        const { chatMessages } = useAppStore.getState();
        const lastMsg = chatMessages[chatMessages.length - 1];
        if (lastMsg && (lastMsg.type === 'streaming' || lastMsg.type === 'generating')) {
          updateMessage(lastMsg.id, { content: lastMsg.content + content, vendor: vendor || lastMsg.vendor, model_name: modelName || lastMsg.model_name });
        } else {
          addMessage({ type: 'streaming', content, vendor, model_name: modelName, role: 'ai' });
        }
      });

      cleanupRef.responseUnsub = onModelResponse((response) => {
        const { chatMessages } = useAppStore.getState();
        const lastMsg = chatMessages[chatMessages.length - 1];
        if (lastMsg) {
          // 修复：streaming 消息已包含完整内容，无需再拼接 response.content
          updateMessage(lastMsg.id, {
            type: 'response',
            content: response.content,
            model_name: response.model_name,
            vendor: response.vendor,
            role: response.role,
            citations: response.citations || [],
          });
        } else {
          addMessage({
            type: 'response',
            content: response.content,
            model_name: response.model_name,
            vendor: response.vendor,
            role: response.role,
            citations: response.citations || [],
          });
        }
        if (convId) {
          conversationApi.sendMessage({
            conversation_id: convId,
            role: 'model',
            content: response.content,
            model_name: response.model_name,
            vendor: response.vendor,
            role_type: response.role,
          }).catch(console.error);
        }
      });

      // 监听 state_change 消息来获取 current_round
      let pendingRound = 0;
      cleanupRef.roundUnsub = debateWs.onMessage((msg) => {
        if (msg.type === 'state_change' && typeof msg.current_round === 'number') {
          pendingRound = msg.current_round;
          const prev = useAppStore.getState().taskStatus;
          setTaskStatus({
            ...(prev ?? {
              task_id: currentTaskIdRef.current ?? '',
              state: 'MODEL_GENERATING' as AppState,
              current_round: 0,
              current_model_index: 0,
              target_rounds: targetRounds,
              total_models: enabledModels.length,
              progress_percent: 0,
            }),
            current_round: msg.current_round as number,
            progress_percent: targetRounds > 0
              ? Math.round((msg.current_round as number / targetRounds) * 100)
              : (msg.new_state === 'ALL_FINISH' ? 100 : 0),
          });
        }
      });

      cleanupRef.stateUnsub = onStateChange((_oldState, newState, taskId) => {
        setTaskStatus({
          task_id: taskId,
          state: newState,
          current_round: pendingRound,  // 使用从消息中获取的值
          current_model_index: 0,
          target_rounds: targetRounds,
          total_models: enabledModels.length,
          progress_percent: newState === 'ALL_FINISH' ? 100 : (targetRounds > 0 ? Math.round((pendingRound / targetRounds) * 100) : 0),
        });
      });

      cleanupRef.permissionUnsub = onToolPermissionRequest((request) => {
        useAppStore.getState().setToolPermissionRequest(request);
      });

      // C8: 工具调用三态 → store（绑定到当前 AI 消息）
      useAppStore.getState().clearToolCalls();
      cleanupRef.toolCallUnsub = onToolCall((record) => {
        useAppStore.getState().upsertToolCall(record);
      });

      // 连接 WebSocket
      await debateWs.connect(task_id);

      // 启动任务(订阅已就绪)
      await taskApi.start(task_id);

      // 15s 超时检测
      const timeout = setTimeout(() => {
        if (isLoading && currentTaskIdRef.current === task_id) {
          setIsLoading(false);
          addMessage({
            type: 'system',
            content: '任务启动超时,请检查模型 API Key 和网络连接',
          });
          debateWs.disconnect();
        }
      }, 15000);

      // 超时定时器也加入清理
      cleanupRef.stateUnsub = (() => {
        const origUnsub = cleanupRef.stateUnsub;
        return () => {
          clearTimeout(timeout);
          if (origUnsub) origUnsub();
        };
      })();

    } catch (error) {
      console.error('Failed to submit:', error);
      addMessage({
        type: 'system',
        content: `错误: ${error instanceof Error ? error.message : '未知错误'}`,
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="p-4 border-t border-dark-500 bg-dark-200">
      <div className="max-w-3xl mx-auto">
        {/* Project Tag */}
        <p className="text-[11px] text-gray-500 mb-2">TruthSeeker</p>

        {/* Input Box */}
        <div className="flex items-end gap-3 bg-dark-300 border border-dark-500 rounded-lg p-3 focus-within:border-primary transition-colors">
          {/* Plus Button */}
          <button
            className="w-8 h-8 flex items-center justify-center rounded-full hover:bg-dark-400 text-gray-400 hover:text-gray-200 transition-colors"
            title="添加附件"
          >
            <Plus size={16} />
          </button>

          {/* Text Input */}
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="随心输入..."
            className="flex-1 bg-transparent border-none resize-none text-sm text-gray-200 placeholder-gray-500 focus:outline-none min-h-[24px] max-h-[150px]"
            rows={1}
            disabled={isLoading}
          />

          {/* Send Button */}
          <button
            onClick={handleSubmit}
            disabled={!input.trim() || isLoading}
            className="w-8 h-8 flex items-center justify-center rounded-full bg-primary hover:bg-primary-dark text-white transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            title="发送"
          >
            <Send size={14} />
          </button>
        </div>

        {/* Warning if no models */}
        {enabledModels.length === 0 && (
          <p className="text-xs text-accent-orange mt-2">
            请先在设置中启用至少一个模型
          </p>
        )}
      </div>
    </div>
  );
}
