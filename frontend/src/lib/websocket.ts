// WebSocket client for real-time debate updates

import type { WsMessage, AppState, ToolPermissionRequestData, TraceEventData, ToolCallRecord } from '../types';

type MessageHandler = (message: WsMessage) => void;

class DebateWebSocket {
  private ws: WebSocket | null = null;
  private taskId: string | null = null;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;
  private handlers: Set<MessageHandler> = new Set();
  private pingInterval: number | null = null;

  connect(taskId: string): Promise<void> {
    return new Promise((resolve, reject) => {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const wsUrl = `${protocol}//${window.location.host}/api/tasks/ws/${taskId}`;
      
      this.taskId = taskId;
      this.ws = new WebSocket(wsUrl);

      this.ws.onopen = () => {
        console.debug('[WS] Connected to task:', taskId);
        this.reconnectAttempts = 0;
        this.startPing();
        resolve();
      };

      this.ws.onmessage = (event) => {
        try {
          // 跳过空数据或非字符串数据
          if (!event.data || typeof event.data !== 'string' || !event.data.trim()) {
            console.warn('[WS] Received empty or non-string data, skipping');
            return;
          }
          const data: WsMessage = JSON.parse(event.data);
          this.handlers.forEach((handler) => handler(data));
        } catch (e) {
          console.error('[WS] Failed to parse message:', e, 'Raw data:', event.data?.slice?.(0, 200));
        }
      };

      this.ws.onerror = (error) => {
        console.error('[WS] Error:', error);
        reject(error);
      };

      this.ws.onclose = () => {
        console.debug('[WS] Disconnected');
        this.stopPing();
        this.attemptReconnect();
      };
    });
  }

  disconnect(): void {
    this.stopPing();
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    this.taskId = null;
    this.handlers.clear();
  }

  send(message: object): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(message));
    }
  }

  sendPing(): void {
    this.send({ type: 'ping' });
  }

  requestStatus(): void {
    this.send({ type: 'get_status' });
  }

  onMessage(handler: MessageHandler): () => void {
    this.handlers.add(handler);
    return () => this.handlers.delete(handler);
  }

  private startPing(): void {
    this.pingInterval = window.setInterval(() => {
      this.sendPing();
    }, 30000); // Ping every 30 seconds
  }

  private stopPing(): void {
    if (this.pingInterval) {
      clearInterval(this.pingInterval);
      this.pingInterval = null;
    }
  }

  private attemptReconnect(): void {
    if (
      this.reconnectAttempts < this.maxReconnectAttempts &&
      this.taskId
    ) {
      this.reconnectAttempts++;
      console.debug(
        `[WS] Attempting reconnect (${this.reconnectAttempts}/${this.maxReconnectAttempts})...`
      );
      
      setTimeout(() => {
        if (this.taskId) {
          this.connect(this.taskId).catch(() => {
            // Reconnect failed, will try again
          });
        }
      }, this.reconnectDelay * this.reconnectAttempts);
    }
  }

  get isConnected(): boolean {
    return this.ws !== null && this.ws.readyState === WebSocket.OPEN;
  }

  get currentTaskId(): string | null {
    return this.taskId;
  }
}

// Singleton instance
export const debateWs = new DebateWebSocket();

// Helper hooks for specific message types
export function onStateChange(
  handler: (oldState: AppState, newState: AppState, taskId: string) => void
): () => void {
  return debateWs.onMessage((msg) => {
    if (msg.type === 'state_change') {
      handler(
        msg.old_state as AppState,
        msg.new_state as AppState,
        msg.task_id as string
      );
    }
  });
}

export function onStreaming(
  handler: (content: string, taskId: string, vendor?: string, modelName?: string) => void
): () => void {
  return debateWs.onMessage((msg) => {
    if (msg.type === 'streaming') {
      handler(
        msg.content as string,
        msg.task_id as string,
        msg.vendor as string,
        msg.model_name as string
      );
    }
  });
}

export function onStreamEnd(
  handler: (content: string, taskId: string) => void
): () => void {
  return debateWs.onMessage((msg) => {
    if (msg.type === 'stream_end') {
      handler(msg.content as string, msg.task_id as string);
    }
  });
}

// C6: 工具权限确认请求
// C8: 工具调用三态推送（running/success/error）
export function onToolCall(
  handler: (record: ToolCallRecord, taskId: string) => void
): () => void {
  return debateWs.onMessage((msg) => {
    if (msg.type === 'tool_call') {
      handler(
        {
          tool_call_id: (msg.tool_call_id as string) || '',
          tool_name: (msg.tool_name as string) || '',
          arguments: (msg.arguments as Record<string, unknown>) || {},
          status: (msg.status as ToolCallRecord['status']) || 'running',
          result_preview: (msg.result_preview as string) || '',
          elapsed_ms: (msg.elapsed_ms as number) || 0,
          step: msg.step as number | undefined,
        },
        (msg.task_id as string) || ''
      );
    }
  });
}

// C7: 实时 trace 事件（C8 面板数据源）
export function onTrace(
  handler: (event: TraceEventData, taskId: string) => void
): () => void {
  return debateWs.onMessage((msg) => {
    if (msg.type === 'trace' && msg.event) {
      handler(msg.event as TraceEventData, (msg.task_id as string) || '');
    }
  });
}

export function onToolPermissionRequest(
  handler: (request: ToolPermissionRequestData, taskId: string) => void
): () => void {
  return debateWs.onMessage((msg) => {
    if (msg.type === 'tool_permission_request') {
      handler(
        {
          request_id: msg.request_id as string,
          tool_name: msg.tool_name as string,
          arguments: (msg.arguments as Record<string, unknown>) || {},
          call_id: msg.call_id as string,
          step: msg.step as number,
        },
        msg.task_id as string
      );
    }
  });
}

export function onModelResponse(
  handler: (response: { round: number; model_index: number; content: string; is_error: boolean; model_name: string; role: string; vendor: string; citations?: import('../types').Citation[] }, taskId: string) => void
): () => void {
  return debateWs.onMessage((msg) => {
    if (msg.type === 'model_response') {
      handler(
        {
          round: msg.round as number,
          model_index: msg.model_index as number,
          content: msg.content as string,
          is_error: Boolean(msg.is_error),
          model_name: (msg.model_name as string) || '',
          role: (msg.role as string) || '',
          vendor: (msg.vendor as string) || '',
          citations: (msg.citations as import('../types').Citation[]) || [],
        },
        msg.task_id as string
      );
    }
  });
}
