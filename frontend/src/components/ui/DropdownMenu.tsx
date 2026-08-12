// Dropdown Menu Component - 通用下拉菜单

import { useState, useRef, useEffect, ReactNode } from 'react';
import { MoreHorizontal } from 'lucide-react';

interface DropdownMenuProps {
  trigger?: ReactNode;
  children: ReactNode;
  align?: 'left' | 'right';
}

export function DropdownMenu({ trigger, children, align = 'right' }: DropdownMenuProps) {
  const [isOpen, setIsOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };

    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [isOpen]);

  const handleItemClick = (callback?: () => void) => {
    callback?.();
    setIsOpen(false);
  };

  return (
    <div className="relative" ref={menuRef}>
      <button
        onClick={(e) => {
          e.stopPropagation();
          setIsOpen(!isOpen);
        }}
        className={`w-5 h-5 flex items-center justify-center rounded-sm hover:bg-dark-500 text-gray-500 hover:text-gray-300 transition-all opacity-0 group-hover:opacity-100 ${
          isOpen ? 'opacity-100 bg-dark-500 text-gray-300' : ''
        }`}
      >
        <MoreHorizontal size={14} />
      </button>

      {isOpen && (
        <div
          className={`absolute z-50 mt-1 min-w-[120px] py-1 bg-dark-200 border border-dark-500 rounded-md shadow-lg ${
            align === 'right' ? 'right-0' : 'left-0'
          }`}
          onClick={(e) => e.stopPropagation()}
        >
          {children}
        </div>
      )}
    </div>
  );
}

interface DropdownMenuItemProps {
  children: ReactNode;
  onClick?: () => void;
  danger?: boolean;
}

export function DropdownMenuItem({ children, onClick, danger }: DropdownMenuItemProps) {
  return (
    <button
      onClick={onClick}
      className={`w-full px-3 py-1.5 text-left text-sm flex items-center gap-2 transition-colors ${
        danger
          ? 'text-red-400 hover:bg-red-500/20'
          : 'text-gray-300 hover:bg-dark-400 hover:text-gray-100'
      }`}
    >
      {children}
    </button>
  );
}
