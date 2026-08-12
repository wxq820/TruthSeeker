// TopBar component - Fixed header with window controls

import { Minus, Square, X } from 'lucide-react';

export function TopBar() {
  return (
    <div className="fixed top-0 left-0 right-0 h-9 bg-dark-50 border-b border-dark-500 flex items-center justify-between px-3 z-50 select-none">
      {/* Left side - App title */}
      <div className="flex items-center gap-2">
        <span className="text-sm font-medium text-gray-200">TruthSeeker</span>
      </div>
      
      {/* Right side - Window controls */}
      <div className="flex items-center gap-1">
        <button
          className="w-7 h-7 flex items-center justify-center rounded-sm hover:bg-dark-400 text-gray-400 hover:text-gray-200 transition-colors"
          title="最小化"
        >
          <Minus size={14} />
        </button>
        <button
          className="w-7 h-7 flex items-center justify-center rounded-sm hover:bg-dark-400 text-gray-400 hover:text-gray-200 transition-colors"
          title="最大化"
        >
          <Square size={12} />
        </button>
        <button
          className="w-7 h-7 flex items-center justify-center rounded-sm hover:bg-red-600 text-gray-400 hover:text-white transition-colors"
          title="关闭"
        >
          <X size={14} />
        </button>
      </div>
    </div>
  );
}
