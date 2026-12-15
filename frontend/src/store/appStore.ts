import { create } from 'zustand';
import type {
  Conversation,
  ChatMessage,
  Model,
  AppState,
  PageType,
  TaskStatus,
  CardMode,
  ToolPermissionRequestData,
  ToolCallRecord,
} from '../types';
import { conversationApi } from '../lib/api';

interface AppStore {
  // UI State
  currentPage: PageType;
  leftPanelOpen: boolean;
  rightPanelOpen: boolean;
  cardMode: CardMode;
  inputTemplate: string;

  // Debate Settings
  debateRounds: number;

  // Data State
  conversations: Conversation[];
  currentConversationId: string | null;
  currentConversationUsed: boolean;
  chatMessages: ChatMessage[];
  modelQueue: Model[];
  taskStatus: TaskStatus | null;
  customVendorLogos: Record<string, string>; // vendor -> logoUrl (用户自定义)
  // C6: 当前等待用户确认的工具调用
  toolPermissionRequest: ToolPermissionRequestData | null;
  // C8: 当前任务的全部工具调用记录（按到达顺序）
  toolCalls: ToolCallRecord[];

  // Streaming State
  streamingContent: string;
  streamingMessageId: string | null;

  // Actions
  setCurrentPage: (page: PageType) => void;
  toggleLeftPanel: () => void;
  toggleRightPanel: () => void;
  setCardMode: (mode: CardMode) => void;
  setInputTemplate: (template: string) => void;
  setDebateRounds: (rounds: number) => void;

  // Conversation Actions
  createConversation: (title: string, preview?: string) => Promise<string>;
  selectConversation: (id: string | null) => void;
  markConversationUsed: () => void;
  resetCurrentConversation: () => void;
  loadConversationMessages: (convId: string) => Promise<void>;
  deleteConversation: (id: string) => void;
  setConversations: (convs: Conversation[]) => void;
  updateConversation: (id: string, updates: Partial<Conversation>) => void;
  togglePinConversation: (id: string) => void;

  // Message Actions
  addMessage: (message: Omit<ChatMessage, 'id' | 'timestamp'>) => void;
  updateMessage: (id: string, updates: Partial<ChatMessage>) => void;
  clearMessages: () => void;

  // Model Actions
  setModelQueue: (models: Model[]) => void;
  toggleModel: (id: string) => void;

  // Task Actions
  setTaskStatus: (status: TaskStatus | null) => void;
  setAppState: (state: AppState) => void;
  setToolPermissionRequest: (req: ToolPermissionRequestData | null) => void;
  /** C8: 记录一次工具调用三态更新，并绑定到当前 AI 消息 */
  upsertToolCall: (record: ToolCallRecord) => void;
  clearToolCalls: () => void;
  incrementRound: () => void;

  // Streaming Actions
  setStreamingContent: (content: string) => void;
  appendStreamingContent: (chunk: string) => void;
  clearStreamingContent: () => void;
  setStreamingMessageId: (id: string | null) => void;

  // Logo Actions
  setCustomVendorLogo: (vendor: string, logoUrl: string) => void;
  removeCustomVendorLogo: (vendor: string) => void;
}

export const useAppStore = create<AppStore>((set) => ({
  // Initial UI State
  currentPage: 'chat',
  leftPanelOpen: true,
  rightPanelOpen: true,
  cardMode: null,
  inputTemplate: '',

  // Debate Settings
  debateRounds: 3,

  // Initial Data State
  conversations: [],
  currentConversationId: null,
  currentConversationUsed: false,
  chatMessages: [],
  modelQueue: [],
  taskStatus: null,
  customVendorLogos: {},
  toolPermissionRequest: null,
  toolCalls: [],

  // Streaming State
  streamingContent: '',
  streamingMessageId: null,

  // UI Actions
  setCurrentPage: (page) => set({ currentPage: page }),
  toggleLeftPanel: () => set((state) => ({ leftPanelOpen: !state.leftPanelOpen })),
  toggleRightPanel: () => set((state) => ({ rightPanelOpen: !state.rightPanelOpen })),
  setCardMode: (mode: CardMode) => set({ cardMode: mode }),
  setInputTemplate: (template: string) => set({ inputTemplate: template }),

  setDebateRounds: (rounds) => set({ debateRounds: rounds }),

  // Conversation Actions
  createConversation: async (title, preview = '') => {
    try {
      // 先调用后端 API 创建对话，获取真实 ID
      const newConv = await conversationApi.create({ title, preview });
      const id = newConv.id;
      const conv: Conversation = {
        id,
        title: newConv.title,
        preview: newConv.preview || '',
        created_at: newConv.created_at,
      };
      set((state) => ({
        conversations: [conv, ...state.conversations],
        currentConversationId: id,
        currentConversationUsed: false,
      }));
      return id;
    } catch (err) {
      console.error('[Store] 创建对话失败:', err);
      // 降级：使用本地 ID
      const id = crypto.randomUUID().slice(0, 8);
      const conv: Conversation = {
        id,
        title,
        preview,
        created_at: new Date().toISOString(),
      };
      set((state) => ({
        conversations: [conv, ...state.conversations],
        currentConversationId: id,
        currentConversationUsed: false,
      }));
      return id;
    }
  },

  selectConversation: (id) => {
    console.log('[Store] selectConversation:', id);
    set({ currentConversationId: id, chatMessages: [], taskStatus: null, currentConversationUsed: false });
    if (id) {
      conversationApi.getMessages(id).then((messages) => {
        console.log('[Store] getMessages result:', messages);
        const chatMsgs: ChatMessage[] = messages.map((m) => ({
          id: m.id,
          type: (m.role === 'user' ? 'user' : m.role_type === 'thinking' ? 'thinking' : 'response') as any,
          content: m.content,
          sender: m.sender,
          model_name: m.model_name,
          vendor: m.vendor,
          role: m.role_type || m.role,
          timestamp: m.created_at,
          tokens_used: m.tokens_used,
        }));
        console.log('[Store] chatMsgs:', chatMsgs);
        set((state) => {
          console.log('[Store] set callback, state.currentConversationId:', state.currentConversationId, 'id:', id);
          if (state.currentConversationId === id) {
            return { chatMessages: chatMsgs, currentConversationUsed: chatMsgs.length > 0 };
          }
          return {};
        });
      }).catch((err) => {
        console.error('[Store] getMessages error:', err);
      });
    }
  },

  markConversationUsed: () => set({ currentConversationUsed: true }),

  resetCurrentConversation: () => set({ chatMessages: [], taskStatus: null, currentConversationUsed: false }),

  loadConversationMessages: async (convId: string) => {
    try {
      const messages = await conversationApi.getMessages(convId);
      const chatMsgs: ChatMessage[] = messages.map((m) => ({
        id: m.id,
        type: (m.role === 'user' ? 'user' : m.role_type === 'thinking' ? 'thinking' : 'response') as any,
        content: m.content,
        sender: m.sender,
        model_name: m.model_name,
        vendor: m.vendor,
        role: m.role_type || m.role,
        timestamp: m.created_at,
        tokens_used: m.tokens_used,
      }));
      set((state) => {
        if (state.currentConversationId === convId) {
          return { chatMessages: chatMsgs };
        }
        return {};
      });
    } catch (err) {
      console.error('Failed to load messages:', err);
    }
  },

  deleteConversation: async (id) => {
    set((state) => ({
      conversations: state.conversations.filter((c) => c.id !== id),
      currentConversationId: state.currentConversationId === id ? null : state.currentConversationId,
      chatMessages: state.currentConversationId === id ? [] : state.chatMessages,
    }));
    conversationApi.delete(id).catch(console.error);
  },

  updateConversation: async (id, updates) => {
    set((state) => ({
      conversations: state.conversations.map((c) =>
        c.id === id ? { ...c, ...updates } : c
      ),
    }));
    conversationApi.update(id, updates).catch(console.error);
  },

  togglePinConversation: async (id) => {
    const conv = useAppStore.getState().conversations.find((c) => c.id === id);
    if (conv) {
      const newPinned = !conv.is_pinned;
      set((state) => ({
        conversations: state.conversations.map((c) =>
          c.id === id ? { ...c, is_pinned: newPinned } : c
        ),
      }));
      conversationApi.update(id, { is_pinned: newPinned }).catch(console.error);
    }
  },

  setConversations: (convs) => set({ conversations: convs }),

  // Logo Actions
  setCustomVendorLogo: (vendor, logoUrl) =>
    set((state) => ({
      customVendorLogos: { ...state.customVendorLogos, [vendor]: logoUrl },
    })),

  removeCustomVendorLogo: (vendor) =>
    set((state) => {
      const newLogos = { ...state.customVendorLogos };
      delete newLogos[vendor];
      return { customVendorLogos: newLogos };
    }),

  // Message Actions
  addMessage: (message) => {
    const newMsg: ChatMessage = {
      ...message,
      id: crypto.randomUUID(),
      timestamp: new Date().toISOString(),
    };
    set((state) => ({
      chatMessages: [...state.chatMessages, newMsg],
    }));
  },

  updateMessage: (id, updates) => set((state) => ({
    chatMessages: state.chatMessages.map((msg) =>
      msg.id === id ? { ...msg, ...updates } : msg
    ),
  })),

  clearMessages: () => set({ chatMessages: [], toolCalls: [] }),

  // Model Actions
  setModelQueue: (models) => set({ modelQueue: models }),

  toggleModel: (id) => set((state) => ({
    modelQueue: state.modelQueue.map((m) =>
      m.id === id ? { ...m, enable: !m.enable } : m
    ),
  })),

  // Task Actions
  setTaskStatus: (status) => set({ taskStatus: status }),

  setAppState: (state) => set((s) => ({
    taskStatus: s.taskStatus ? { ...s.taskStatus, state } : null,
  })),

  setToolPermissionRequest: (req) => set({ toolPermissionRequest: req }),

  // C8: 按 tool_call_id 去重更新全局列表，并同步到当前 AI 消息
  upsertToolCall: (record) => set((state) => {
    const exists = state.toolCalls.some((c) => c.tool_call_id === record.tool_call_id);
    const toolCalls = exists
      ? state.toolCalls.map((c) => c.tool_call_id === record.tool_call_id ? { ...c, ...record } : c)
      : [...state.toolCalls, record];

    // 绑定到最近一条 AI 消息（generating/streaming 优先），保证面板出现在气泡下方
    const chatMessages = [...state.chatMessages];
    for (let i = chatMessages.length - 1; i >= 0; i--) {
      const msg = chatMessages[i];
      if (msg.type === 'generating' || msg.type === 'streaming' || msg.type === 'response') {
        const current = msg.tool_calls || [];
        const idx = current.findIndex((c) => c.tool_call_id === record.tool_call_id);
        const updated = idx >= 0
          ? current.map((c) => c.tool_call_id === record.tool_call_id ? { ...c, ...record } : c)
          : [...current, record];
        chatMessages[i] = { ...msg, tool_calls: updated };
        break;
      }
    }

    return { toolCalls, chatMessages };
  }),

  clearToolCalls: () => set({ toolCalls: [] }),

  incrementRound: () => set((state) => ({
    taskStatus: state.taskStatus
      ? { ...state.taskStatus, current_round: state.taskStatus.current_round + 1 }
      : null,
  })),

  // Streaming Actions
  setStreamingContent: (content) => set({ streamingContent: content }),
  appendStreamingContent: (chunk) => set((state) => ({
    streamingContent: state.streamingContent + chunk,
  })),
  clearStreamingContent: () => set({ streamingContent: '', streamingMessageId: null }),
  setStreamingMessageId: (id) => set({ streamingMessageId: id }),
}));
