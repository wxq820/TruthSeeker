// ChatBubble component - Individual message bubble

import type { ChatMessage } from '../../types';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { useAppStore } from '../../store/appStore';
import { getVendorLogo } from '../../lib/vendorLogos';
import { Bot } from 'lucide-react';
import { ToolCallPanel } from './ToolCallPanel';
import { CitationList } from './CitationList';

interface ChatBubbleProps {
  message: ChatMessage;
}

export function ChatBubble({ message }: ChatBubbleProps) {
  const { customVendorLogos } = useAppStore();

  const formatTime = (timestamp: string) => {
    const date = new Date(timestamp);
    return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
  };

  // 获取厂商 logo
  const getLogoSrc = (vendor?: string) => {
    if (!vendor) return null;
    // 优先使用自定义 logo
    if (customVendorLogos[vendor]) return customVendorLogos[vendor];
    // 其次使用预设 logo
    const preset = getVendorLogo(vendor);
    return preset?.logoUrl || null;
  };

  const vendor = message.vendor;
  const logoSrc = getLogoSrc(vendor);
  // 发言者名称：优先显示具体模型名（如 gpt-6-astra），缺失时回退到厂商名
  const senderName = message.model_name || vendor;

  const renderAiBubble = (content: React.ReactNode) => (
    <div className="flex justify-start items-start">
      {/* Logo 区域：顶部与发言者名字齐平 */}
      <div className="flex-shrink-0 w-8 h-8 mr-2">
        {logoSrc ? (
          <img
            src={logoSrc}
            alt={vendor || 'AI'}
            className="w-full h-full rounded-lg object-contain bg-white"
            onError={(e) => {
              (e.target as HTMLImageElement).style.display = 'none';
            }}
          />
        ) : (
          <div className="w-full h-full rounded-lg bg-dark-400 flex items-center justify-center">
            <Bot size={16} className="text-gray-400" />
          </div>
        )}
      </div>
      {/* 名字 + 消息内容（企业微信群聊样式） */}
      <div className="min-w-0">
        {senderName && (
          <p className="text-xs text-gray-400 mb-1 leading-tight">{senderName}</p>
        )}
        {content}
        {message.citations && message.citations.length > 0 && (
          <CitationList citations={message.citations} />
        )}
        {/* C8: 该次发言期间的工具调用轨迹 */}
        {message.tool_calls && message.tool_calls.length > 0 && (
          <ToolCallPanel calls={message.tool_calls} />
        )}
      </div>
    </div>
  );

  const renderContent = () => {
    switch (message.type) {
      case 'user':
        return (
          <div className="flex justify-end">
            <div className="max-w-[75%] bg-primary text-white px-4 py-3 rounded-2xl rounded-br-sm">
              <p className="text-sm whitespace-pre-wrap">{message.content}</p>
            </div>
          </div>
        );

      case 'ai':
      case 'response':
        return renderAiBubble(
          <div className="max-w-[75%] bg-dark-300 text-gray-200 px-4 py-3 rounded-2xl rounded-bl-sm border border-dark-500">
            <div className="text-sm [&_del]:text-amber-500/70 [&_p]:my-1 [&_h1]:text-lg [&_h1]:font-bold [&_h1]:mb-2 [&_h2]:text-base [&_h2]:font-semibold [&_h2]:mb-1 [&_h3]:text-sm [&_h3]:font-medium [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_li]:my-0.5 [&_code]:bg-dark-400 [&_code]:px-1 [&_code]:py-0.5 [&_code]:rounded [&_code]:text-xs [&_pre]:bg-dark-400 [&_pre]:p-3 [&_pre]:rounded-lg [&_pre]:overflow-x-auto [&_pre]:my-2 [&_blockquote]:border-l-2 [&_blockquote]:border-dark-500 [&_blockquote]:pl-3 [&_blockquote]:text-gray-400 [&_table]:w-full [&_table]:border-collapse [&_th]:border [&_th]:border-dark-500 [&_th]:p-1 [&_td]:border [&_td]:border-dark-500 [&_td]:p-1 [&_hr]:border-dark-500 [&_strong]:font-semibold [&_em]:italic">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
            </div>
          </div>
        );

      case 'thinking':
        return renderAiBubble(
          <div className="max-w-[75%] bg-dark-300 text-gray-400 px-4 py-3 rounded-2xl border border-dark-500">
            <div className="flex items-center gap-2">
              <span className="animate-pulse">⏳</span>
              <p className="text-sm whitespace-pre-wrap">{message.content}</p>
            </div>
          </div>
        );

      case 'generating':
        return renderAiBubble(
          <div className="max-w-[75%] bg-dark-300 text-gray-400 px-4 py-3 rounded-2xl border border-primary/20">
            <div className="flex items-center gap-2">
              <span className="animate-pulse text-primary">⏳</span>
              <p className="text-sm">{message.content}</p>
            </div>
          </div>
        );

      case 'streaming':
        return renderAiBubble(
          <div className="max-w-[75%] bg-dark-300 text-gray-300 px-4 py-3 rounded-2xl border border-primary/30">
            <p className="text-sm whitespace-pre-wrap">{message.content}</p>
          </div>
        );

      case 'system':
        return (
          <div className="flex justify-center">
            <div className="bg-dark-300 text-gray-400 px-4 py-2 rounded-lg border border-dark-500">
              <p className="text-xs text-center">{message.content}</p>
            </div>
          </div>
        );

      case 'intervention':
        return (
          <div className="flex justify-center">
            <div className="bg-accent-purple/10 text-accent-purple px-4 py-2 rounded-lg border border-accent-purple/30">
              <p className="text-xs text-center">📝 干预: {message.content}</p>
            </div>
          </div>
        );

      default:
        return (
          <div className="flex justify-start">
            <div className="bg-dark-300 text-gray-300 px-4 py-3 rounded-2xl border border-dark-500">
              <div className="text-sm [&_p]:my-1">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
              </div>
            </div>
          </div>
        );
    }
  };

  return (
    <div className="animate-fadeIn">
      {renderContent()}
      {message.type !== 'system' && (
        <p className={`text-[11px] text-gray-500 mt-1 ${
          message.type === 'user' ? 'text-right mr-2' : 'ml-2'
        }`}>
          {formatTime(message.timestamp)}
        </p>
      )}
    </div>
  );
}
