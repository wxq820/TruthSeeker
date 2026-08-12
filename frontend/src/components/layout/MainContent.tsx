// MainContent component - Main content area with welcome cards or chat

import { ChevronLeft, ChevronRight } from 'lucide-react';
import { useAppStore } from '../../store/appStore';
import { WelcomeCards } from '../chat/WelcomeCards';
import { ChatArea } from '../chat/ChatArea';
import { BottomInput } from './BottomInput';

export function MainContent() {
  const { rightPanelOpen, toggleRightPanel, chatMessages } = useAppStore();

  const hasMessages = chatMessages.length > 0;

  return (
    <div className="flex-1 flex flex-col h-[calc(100vh-36px)] bg-dark-200">
      {/* Toggle Button */}
      <div className="flex items-center justify-end p-2 border-b border-dark-500">
        <button
          onClick={toggleRightPanel}
          className="flex items-center gap-1 px-2 py-1 rounded-sm text-gray-400 hover:text-gray-200 hover:bg-dark-400 transition-colors"
          title={rightPanelOpen ? '隐藏配置面板' : '显示配置面板'}
        >
          {rightPanelOpen ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
          <span className="text-xs">{rightPanelOpen ? '隐藏' : '显示'}面板</span>
        </button>
      </div>

      {/* Content Area */}
      <div className="flex-1 overflow-y-auto">
        {hasMessages ? <ChatArea /> : <WelcomeCards />}
      </div>

      {/* Bottom Input */}
      <BottomInput />
    </div>
  );
}
