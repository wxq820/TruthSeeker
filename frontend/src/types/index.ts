// Type definitions for TruthSeeker

export type AppState = 'INIT' | 'MODEL_GENERATING' | 'WAITING_USER' | 'WAITING_TOOL_PERMISSION' | 'ALL_FINISH' | 'ERROR';

export type PageType = 'chat' | 'history' | 'settings';

export type CardMode = 'analysis' | 'debate' | 'writing' | 'code' | null;

export type MessageType = 'user' | 'ai' | 'system' | 'thinking' | 'response' | 'intervention' | 'streaming' | 'generating';

export interface Conversation {
  id: string;
  title: string;
  preview: string;
  created_at: string;
  is_pinned?: boolean;
}

export interface ChatMessage {
  id: string;
  type: MessageType;
  content: string;
  sender?: string;
  model_name?: string;
  vendor?: string;
  role?: string;
  timestamp: string;
  tokens_used?: number;
  is_streaming?: boolean;
  /** C8: 该条发言期间发生的工具调用（折叠面板展示） */
  tool_calls?: ToolCallRecord[];
  /** D5: 发言中出现的段落级引用（随消息落库，可回放） */
  citations?: Citation[];
}

export interface Model {
  id: string;
  vendor: string;
  model_name: string;
  display_name?: string;
  api_key?: string;
  // 服务端永不返回 key 明文；只返回配置状态与非敏感指纹
  api_key_configured?: boolean;
  api_key_fingerprint?: string;
  base_url?: string;
  enable: boolean;
  sort_index: number;
}

export interface Task {
  task_id: string;
  title: string;
  requirement: string;
  state: AppState;
  current_round: number;
  target_rounds: number;
  model_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface TaskStatus {
  task_id: string;
  state: AppState;
  current_round: number;
  current_model_index: number;
  target_rounds: number;
  total_models: number;
  progress_percent: number;
  current_model_name?: string;
  current_role?: string;
}

// WebSocket message types
export type WsMessageType =
  | 'connected'
  | 'state_change'
  | 'streaming'
  | 'stream_end'
  | 'model_response'
  | 'intervention_acknowledged'
  | 'tool_permission_request'
  | 'tool_permission_resolved'
  | 'trace'
  | 'tool_call'
  | 'user_intervention'
  | 'progress'
  | 'error'
  | 'ping'
  | 'pong'
  | 'status_update';

export interface ToolPermissionRequestData {
  request_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  call_id?: string;
  step?: number;
  task_id?: string;
}

export type ToolCallStatus = 'running' | 'success' | 'error';

/** C8: 一次工具调用的可视化记录（与后端 tool_call WS 消息同构）。 */
export interface ToolCallRecord {
  tool_call_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  status: ToolCallStatus;
  result_preview: string;
  elapsed_ms: number;
  step?: number;
}

// D5: 段落级引用记录（kind=ref 可点击还原原文）
export interface Citation {
  kind: 'ref' | 'uncertain' | 'conflict';
  doc_id?: string;
  chunk_index?: number;
  start_char?: number;
  end_char?: number;
  heading_path?: string;
  quote?: string;
  text?: string;
  start_offset: number;
  end_offset: number;
}

export interface TraceEventData {
  task_id: string;
  step: number;
  timestamp: string;
  phase: 'model_call' | 'tool_call' | 'tool_result' | 'finalize';
  status: 'success' | 'error' | 'timeout' | 'skipped';
  model_name: string;
  reasoning_preview: string;
  tool_name: string;
  tool_args: Record<string, unknown>;
  tool_result_preview: string;
  elapsed_ms: number;
  error_message: string | null;
  tokens_used: number;
  seq: number;
}

export interface WsMessage {
  type: WsMessageType;
  task_id?: string;
  [key: string]: unknown;
}

// API request/response types
export interface CreateTaskRequest {
  requirement: string;
  title?: string;
  target_rounds?: number;
  model_ids?: string[];
}

export interface InterruptRequest {
  action: 'CONTINUE' | 'MODIFY' | 'STOP';
  content?: string;
}

export interface ConversationMessage {
  id: string;
  conversation_id: string;
  role: string;
  content: string;
  sender?: string;
  model_name?: string;
  vendor?: string;
  role_type?: string;
  tokens_used: number;
  created_at: string;
}

export interface CreateConversationRequest {
  title: string;
  preview?: string;
}

export interface SendMessageRequest {
  conversation_id: string;
  role: string;
  content: string;
  sender?: string;
  model_name?: string;
  vendor?: string;
  role_type?: string;
  tokens_used?: number;
}
