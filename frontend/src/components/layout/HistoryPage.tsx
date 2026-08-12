// History page - Full conversation history view

import { useEffect, useState } from 'react';
import { Search, Calendar, Bot, Trash2, ArrowLeft, MessageSquare } from 'lucide-react';
import { useAppStore } from '../../store/appStore';
import { conversationApi } from '../../lib/api';
import type { Conversation } from '../../types';

export function HistoryPage() {
  const {
    conversations,
    setConversations,
    selectConversation,
    deleteConversation,
    setCurrentPage,
  } = useAppStore();

  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(false);

  // Load conversations
  useEffect(() => {
    setLoading(true);
    conversationApi.list().then((convs) => {
      setConversations(convs.map((c: any) => ({
        id: c.id,
        title: c.title,
        preview: c.preview || '',
        created_at: c.created_at,
        is_pinned: c.is_pinned || false,
      })));
      setLoading(false);
    }).catch((err) => {
      console.error('Failed to load conversations:', err);
      setLoading(false);
    });
  }, [setConversations]);

  // Filter by search
  const filteredConversations = conversations.filter((conv) =>
    conv.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    conv.preview.toLowerCase().includes(searchQuery.toLowerCase())
  );

  // Group by date
  const groupedConversations = filteredConversations.reduce((groups, conv) => {
    const date = new Date(conv.created_at).toLocaleDateString('zh-CN', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    });
    if (!groups[date]) {
      groups[date] = [];
    }
    groups[date].push(conv);
    return groups;
  }, {} as Record<string, Conversation[]>);

  const handleSelectConversation = (convId: string) => {
    selectConversation(convId);
    setCurrentPage('chat');
  };

  const handleDelete = async (e: React.MouseEvent, convId: string) => {
    e.stopPropagation();
    if (confirm('确定要删除这个对话吗？')) {
      deleteConversation(convId);
    }
  };

  return (
    <div className="flex-1 h-[calc(100vh-36px)] bg-dark-200 flex flex-col">
      {/* Header */}
      <div className="p-4 border-b border-dark-500">
        <div className="flex items-center gap-4">
          <button
            onClick={() => setCurrentPage('chat')}
            className="p-2 rounded-lg hover:bg-dark-300 text-gray-400 hover:text-gray-200 transition-colors"
          >
            <ArrowLeft size={20} />
          </button>
          <h1 className="text-lg font-semibold text-gray-100">对话历史</h1>
        </div>
      </div>

      {/* Search */}
      <div className="p-4">
        <div className="relative">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="搜索对话..."
            className="w-full pl-10 pr-4 py-2 bg-dark-300 border border-dark-500 rounded-lg text-gray-200 placeholder-gray-500 focus:outline-none focus:border-primary"
          />
        </div>
      </div>

      {/* Conversation List */}
      <div className="flex-1 overflow-y-auto px-4">
        {loading ? (
          <div className="flex items-center justify-center py-8">
            <p className="text-gray-500">加载中...</p>
          </div>
        ) : filteredConversations.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-8 text-gray-500">
            <MessageSquare size={48} className="mb-4 opacity-50" />
            <p>{searchQuery ? '没有找到匹配的对话' : '暂无历史记录'}</p>
          </div>
        ) : (
          Object.entries(groupedConversations).map(([date, convs]) => (
            <div key={date} className="mb-6">
              <p className="text-xs text-gray-500 mb-2 flex items-center gap-2">
                <Calendar size={12} />
                {date}
              </p>
              <div className="space-y-1">
                {convs.map((conv) => (
                  <div
                    key={conv.id}
                    onClick={() => handleSelectConversation(conv.id)}
                    className="group flex items-center gap-3 p-3 rounded-lg hover:bg-dark-300 cursor-pointer transition-colors"
                  >
                    <Bot size={16} className="text-gray-500 flex-shrink-0" />
                    <div className="flex-1 min-w-0">
                      <p className="text-sm text-gray-200 truncate">{conv.title}</p>
                      {conv.preview && (
                        <p className="text-xs text-gray-500 truncate mt-0.5">{conv.preview}</p>
                      )}
                    </div>
                    <button
                      onClick={(e) => handleDelete(e, conv.id)}
                      className="p-1.5 rounded hover:bg-dark-400 text-gray-500 hover:text-accent-red opacity-0 group-hover:opacity-100 transition-opacity"
                      title="删除"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
