// Sidebar component - Left navigation panel

import { useEffect, useState, useRef } from 'react';
import { Search, Plus, Settings, History, Bot, Pin, PinOff, Pencil, Trash2 } from 'lucide-react';
import { useAppStore } from '../../store/appStore';
import { conversationApi, modelApi } from '../../lib/api';
import { DropdownMenu, DropdownMenuItem } from '../ui/DropdownMenu';

function ConversationItem({ conversation }: { conversation: ReturnType<typeof useAppStore.getState>['conversations'][0] }) {
  const { currentConversationId, selectConversation, deleteConversation, setCurrentPage, updateConversation, togglePinConversation } = useAppStore();
  const [isRenaming, setIsRenaming] = useState(false);
  const [renameValue, setRenameValue] = useState(conversation.title);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (isRenaming && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [isRenaming]);

  const handleRename = () => {
    if (renameValue.trim() && renameValue !== conversation.title) {
      updateConversation(conversation.id, { title: renameValue.trim() });
    } else {
      setRenameValue(conversation.title);
    }
    setIsRenaming(false);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleRename();
    } else if (e.key === 'Escape') {
      setRenameValue(conversation.title);
      setIsRenaming(false);
    }
  };

  return (
    <div
      className={`group flex items-center gap-2 px-3 py-2 rounded-md cursor-pointer transition-colors mb-1 ${
        currentConversationId === conversation.id
          ? 'bg-primary/15 text-primary'
          : 'text-gray-400 hover:bg-dark-400 hover:text-gray-200'
      }`}
      onClick={() => !isRenaming && (selectConversation(conversation.id), setCurrentPage('chat'))}
    >
      <Bot size={14} className="flex-shrink-0" />
      {isRenaming ? (
        <input
          ref={inputRef}
          type="text"
          value={renameValue}
          onChange={(e) => setRenameValue(e.target.value)}
          onBlur={handleRename}
          onKeyDown={handleKeyDown}
          className="flex-1 text-sm bg-dark-300 border border-primary rounded px-1 py-0.5 text-gray-100 outline-none"
          onClick={(e) => e.stopPropagation()}
        />
      ) : (
        <span className="flex-1 text-sm truncate">
          {conversation.is_pinned && <Pin size={10} className="inline mr-1 text-primary" />}
          {conversation.title.length > 16 ? conversation.title.slice(0, 16) + '...' : conversation.title}
        </span>
      )}
      <DropdownMenu>
        <DropdownMenuItem onClick={() => togglePinConversation(conversation.id)}>
          {conversation.is_pinned ? <><PinOff size={14} /> 取消置顶</> : <><Pin size={14} /> 置顶</>}
        </DropdownMenuItem>
        <DropdownMenuItem onClick={() => setIsRenaming(true)}>
          <Pencil size={14} /> 重命名
        </DropdownMenuItem>
        <DropdownMenuItem onClick={() => deleteConversation(conversation.id)} danger>
          <Trash2 size={14} /> 删除
        </DropdownMenuItem>
      </DropdownMenu>
    </div>
  );
}

export function Sidebar() {
  const {
    conversations,
    currentConversationId,
    selectConversation,
    createConversation,
    setCurrentPage,
    setConversations,
    currentPage,
    resetCurrentConversation,
    chatMessages,
    currentConversationUsed,
    modelQueue,
  } = useAppStore();

  // 启动时从后端加载对话列表
  useEffect(() => {
    conversationApi.list().then((convs) => {
      setConversations(convs.map((c: any) => ({
        id: c.id,
        title: c.title,
        preview: c.preview || '',
        created_at: c.created_at,
        is_pinned: c.is_pinned || false,
      })));
    }).catch(console.error);
  }, [setConversations]);

  // 模型列表尚未加载时拉取一次（右面板/设置页打开前 store 里是空的）
  useEffect(() => {
    if (modelQueue.length === 0) {
      modelApi.list().then((models) => useAppStore.getState().setModelQueue(models)).catch(console.error);
    }
  }, [modelQueue.length]);

  const handleNewChat = () => {
    if (currentConversationId && !currentConversationUsed && chatMessages.length === 0) {
      // 当前对话为空(未使用),直接复用并清空
      resetCurrentConversation();
    } else {
      // 创建新对话
      createConversation('新对话', '').then((id) => selectConversation(id));
    }
    setCurrentPage('chat');
  };

  return (
    <div className="w-[260px] min-w-[260px] h-[calc(100vh-36px)] bg-dark-100 border-r border-dark-500 flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-3 border-b border-dark-500">
        <span className="text-sm font-semibold text-gray-200">对话</span>
        <button
          className="w-7 h-7 flex items-center justify-center rounded-sm hover:bg-dark-400 text-gray-400 hover:text-gray-200 transition-colors"
          title="搜索"
        >
          <Search size={14} />
        </button>
      </div>

      {/* New Chat Button */}
      <div className="p-2">
        <button
          onClick={handleNewChat}
          className="w-full flex items-center gap-2 px-3 py-2 rounded-md bg-primary hover:bg-primary-dark text-white text-sm font-medium transition-colors"
        >
          <Plus size={16} />
          新建对话
        </button>
      </div>

      {/* Divider */}
      <div className="px-3">
        <p className="text-[11px] text-gray-500 uppercase tracking-wide mb-2">
          最近对话
        </p>
      </div>

      {/* Conversation List */}
      <div className="flex-1 overflow-y-auto px-2">
        {conversations.length === 0 ? (
          <p className="text-xs text-gray-500 px-3 py-2">暂无历史记录</p>
        ) : (
          (() => {
            // Sort: pinned first, then by created_at desc
            const sorted = [...conversations].sort((a, b) => {
              if (a.is_pinned && !b.is_pinned) return -1;
              if (!a.is_pinned && b.is_pinned) return 1;
              return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
            });
            return sorted.map((conv) => (
              <ConversationItem key={conv.id} conversation={conv} />
            ));
          })()
        )}
      </div>

      {/* Bottom Navigation */}
      <div className="p-2 border-t border-dark-500">
        <div className="flex gap-2">
          <button
            onClick={() => setCurrentPage('settings')}
            className={`flex-1 flex items-center justify-center gap-2 px-3 py-2 rounded-md text-sm transition-colors ${
              currentPage === 'settings'
                ? 'bg-dark-400 text-gray-200'
                : 'text-gray-400 hover:bg-dark-400 hover:text-gray-200'
            }`}
          >
            <Settings size={14} />
            设置
          </button>
          <button
            onClick={() => setCurrentPage('history')}
            className={`flex-1 flex items-center justify-center gap-2 px-3 py-2 rounded-md text-sm transition-colors ${
              currentPage === 'history'
                ? 'bg-dark-400 text-gray-200'
                : 'text-gray-400 hover:bg-dark-400 hover:text-gray-200'
            }`}
          >
            <History size={14} />
            历史
          </button>
        </div>
      </div>

      {/* Model Status */}
      <div className="px-3 py-2 border-t border-dark-500">
        <p className="text-xs text-gray-500">
          {modelQueue.filter((m) => m.enable).length}/{modelQueue.length} 模型已启用
        </p>
      </div>
    </div>
  );
}
