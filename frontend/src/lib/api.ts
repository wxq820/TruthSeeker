// API client for TruthSeeker backend

import type {
  CreateTaskRequest,
  InterruptRequest,
  Model,
  TaskStatus,
  Conversation,
  ConversationMessage,
  CreateConversationRequest,
  SendMessageRequest,
  TraceEventData
} from '../types';

const API_BASE = '/api';

async function fetchJson<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
  });

  if (!response.ok) {
    const text = await response.text().catch(() => '');
    let errorMsg;
    try {
      errorMsg = JSON.parse(text)?.detail || `HTTP ${response.status}`;
    } catch {
      errorMsg = text || `HTTP ${response.status}`;
    }
    throw new Error(errorMsg);
  }

  const text = await response.text();
  if (!text.trim()) {
    return {} as T;
  }
  return JSON.parse(text);
}

// Task APIs
export const taskApi = {
  create: (data: CreateTaskRequest) =>
    fetchJson<{ success: boolean; task_id: string; title: string }>(
      `${API_BASE}/tasks`,
      { method: 'POST', body: JSON.stringify(data) }
    ),
  
  get: (taskId: string) =>
    fetchJson<Conversation>(`${API_BASE}/tasks/${taskId}`),
  
  list: () =>
    fetchJson<Conversation[]>(`${API_BASE}/tasks`),
  
  getStatus: (taskId: string) =>
    fetchJson<TaskStatus>(`${API_BASE}/tasks/${taskId}/status`),
  
  start: (taskId: string) =>
    fetchJson<{ success: boolean; message: string }>(
      `${API_BASE}/tasks/${taskId}/start`,
      { method: 'POST' }
    ),
  
  interrupt: (taskId: string, data: InterruptRequest) =>
    fetchJson<{ success: boolean; message: string }>(
      `${API_BASE}/tasks/${taskId}/interrupt`,
      { method: 'POST', body: JSON.stringify(data) }
    ),

  // C6: 工具权限确认（唤醒等待中的 agent 循环）
  decideToolPermission: (taskId: string, requestId: string, approved: boolean) =>
    fetchJson<{ success: boolean; request_id: string; approved: boolean }>(
      `${API_BASE}/tasks/${taskId}/tool-permission`,
      { method: 'POST', body: JSON.stringify({ request_id: requestId, approved }) }
    ),
  
  // C7: Agent 决策轨迹（前端 C8 面板数据源）
  getTrace: (taskId: string) =>
    fetchJson<{ task_id: string; events: TraceEventData[]; count: number }>(
      `${API_BASE}/tasks/${taskId}/trace`
    ),

  delete: (taskId: string) =>
    fetchJson<{ success: boolean; message: string }>(
      `${API_BASE}/tasks/${taskId}`,
      { method: 'DELETE' }
    ),
};

// Model APIs
export const modelApi = {
  list: () =>
    fetchJson<Model[]>(`${API_BASE}/models`),
  
  getEnabled: () =>
    fetchJson<Model[]>(`${API_BASE}/models/enabled`),
  
  get: (modelId: string) =>
    fetchJson<Model>(`${API_BASE}/models/${modelId}`),
  
  create: (data: Omit<Model, 'id'>) =>
    fetchJson<Model>(`${API_BASE}/models`, { method: 'POST', body: JSON.stringify(data) }),
  
  update: (modelId: string, data: Partial<Model>) =>
    fetchJson<Model>(
      `${API_BASE}/models/${modelId}`,
      { method: 'PUT', body: JSON.stringify(data) }
    ),

  reorder: (order: { id: string; sort_index: number }[]) =>
    fetchJson<Model[]>(
      `${API_BASE}/models/reorder`,
      { method: 'POST', body: JSON.stringify({ order }) }
    ),
  
  delete: (modelId: string) =>
    fetchJson<{ success: boolean; message: string }>(
      `${API_BASE}/models/${modelId}`,
      { method: 'DELETE' }
    ),
  
  toggle: (modelId: string) =>
    fetchJson<{ success: boolean; model_id: string; enable: boolean }>(
      `${API_BASE}/models/${modelId}/toggle`,
      { method: 'POST' }
    ),
  
  validate: (data: { vendor: string; model_name: string; api_key: string }) =>
    fetchJson<{ valid: boolean; message: string }>(
      `${API_BASE}/models/validate`,
      { method: 'POST', body: JSON.stringify(data) }
    ),

  getVendorModels: (data: { vendor: string; api_key: string; base_url?: string }) =>
    fetchJson<{ vendor: string; models: string[]; success: boolean; error?: string }>(
      `${API_BASE}/models/vendor-models`,
      { method: 'POST', body: JSON.stringify(data) }
    ),
};

// Conversation APIs
export const conversationApi = {
  create: (data: CreateConversationRequest) =>
    fetchJson<Conversation>(
      `${API_BASE}/conversations`,
      { method: 'POST', body: JSON.stringify(data) }
    ),

  list: () =>
    fetchJson<Conversation[]>(`${API_BASE}/conversations`),

  get: (convId: string) =>
    fetchJson<Conversation>(`${API_BASE}/conversations/${convId}`),

  delete: (convId: string) =>
    fetchJson<{ success: boolean; message: string }>(
      `${API_BASE}/conversations/${convId}`,
      { method: 'DELETE' }
    ),

  update: (convId: string, data: { title?: string; preview?: string; is_pinned?: boolean }) =>
    fetchJson<Conversation>(
      `${API_BASE}/conversations/${convId}`,
      { method: 'PUT', body: JSON.stringify(data) }
    ),

  getMessages: (convId: string) =>
    fetchJson<ConversationMessage[]>(`${API_BASE}/conversations/${convId}/messages`),

  sendMessage: (data: SendMessageRequest) =>
    fetchJson<ConversationMessage>(
      `${API_BASE}/conversations/messages`,
      { method: 'POST', body: JSON.stringify(data) }
    ),

  updateMessage: (msgId: string, content: string) =>
    fetchJson<ConversationMessage>(
      `${API_BASE}/conversations/messages/${msgId}`,
      { method: 'PUT', body: JSON.stringify({ content }) }
    ),

  autoTitle: (convId: string) =>
    fetchJson<{ updated: boolean; title: string }>(
      `${API_BASE}/conversations/${convId}/auto-title`,
      { method: 'POST' }
    ),
};

// RAG APIs (D5: 段落级引用溯源)
export const ragApi = {
  getPassage: (docId: string, startChar: number, endChar: number) =>
    fetchJson<{ doc_id: string; start_char: number; end_char: number; content: string }>(
      `${API_BASE}/rag/documents/${encodeURIComponent(docId)}/passage?start_char=${startChar}&end_char=${endChar}`
    ),
  getDocument: (docId: string) =>
    fetchJson<{ doc_id: string; doc_name: string; content: string }>(
      `${API_BASE}/rag/documents/${encodeURIComponent(docId)}`
    ),
  search: (q: string, topK = 5) =>
    fetchJson<Array<Record<string, unknown> & { doc_id: string; heading_path: string; start_char: number; end_char: number; content: string }>>(
      `${API_BASE}/rag/search?q=${encodeURIComponent(q)}&top_k=${topK}`
    ),
};

// Prompt APIs
export interface Prompt {
  id: string;
  role: string;
  name: string;
  description: string | null;
  prompt_template: string;
  created_at: string;
  updated_at: string;
}

export const promptApi = {
  list: () =>
    fetchJson<Prompt[]>(`${API_BASE}/prompts`),

  get: (promptId: string) =>
    fetchJson<Prompt>(`${API_BASE}/prompts/${promptId}`),

  create: (data: { role: string; name: string; description?: string; prompt_template: string }) =>
    fetchJson<Prompt>(`${API_BASE}/prompts`, { method: 'POST', body: JSON.stringify(data) }),

  update: (promptId: string, data: { name?: string; description?: string; prompt_template?: string }) =>
    fetchJson<Prompt>(`${API_BASE}/prompts/${promptId}`, { method: 'PUT', body: JSON.stringify(data) }),

  delete: (promptId: string) =>
    fetchJson<{ success: boolean; message: string }>(`${API_BASE}/prompts/${promptId}`, { method: 'DELETE' }),
};

// Health check
export const healthCheck = () =>
  fetchJson<{ status: string }>('/api/health');
