// WelcomeCards component - Empty state with feature cards

import { Brain, GitCompareArrows, FileText, Code2 } from 'lucide-react';
import { useAppStore } from '../../store/appStore';
import type { CardMode } from '../../types';

interface CardData {
  icon: React.ReactNode;
  color: string;
  title: string;
  description: string;
  mode: CardMode;
  template: string;
}

const cards: CardData[] = [
  {
    icon: <Brain size={24} />,
    color: '#4A90D9',
    title: '深度分析',
    description: '复杂问题多角度拆解',
    mode: 'analysis',
    template: '请对以下问题进行深度分析，从多个角度拆解问题，提供全面的分析框架：\n\n',
  },
  {
    icon: <GitCompareArrows size={24} />,
    color: '#BF5AF2',
    title: '辩论求真',
    description: '多模型观点交叉验证',
    mode: 'debate',
    template: '请对以下观点进行辩论，要求：\n1. 提出支持论据\n2. 提出反对论据\n3. 给出最终判断\n\n',
  },
  {
    icon: <FileText size={24} />,
    color: '#34C759',
    title: '文案优化',
    description: '文章逻辑与表达润色',
    mode: 'writing',
    template: '请优化以下文案，提升逻辑性和表达力：\n\n',
  },
  {
    icon: <Code2 size={24} />,
    color: '#FF9500',
    title: '代码审查',
    description: '代码质量与最佳实践',
    mode: 'code',
    template: '请审查以下代码，指出问题并提供改进建议：\n\n```\n\n```',
  },
];

export function WelcomeCards() {
  const { setInputTemplate, setCardMode } = useAppStore();

  const handleCardClick = (mode: CardMode, template: string) => {
    setCardMode(mode);
    setInputTemplate(template);
  };

  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] px-4">
      {/* Decorative Icon */}
      <div className="text-5xl mb-6 opacity-30">✦</div>

      {/* Title */}
      <h2 className="text-2xl font-medium text-gray-200 mb-8">
        我们可以探讨什么？
      </h2>

      {/* Cards */}
      <div className="flex flex-wrap gap-4 max-w-[700px] justify-center">
        {cards.map((card, index) => (
          <button
            key={index}
            onClick={() => handleCardClick(card.mode, card.template)}
            className="w-[150px] p-4 bg-dark-300 border border-dark-500 rounded-lg cursor-pointer transition-all hover:border-dark-600 hover:bg-dark-400 hover:-translate-y-0.5 text-center"
            style={{ borderTopWidth: '3px', borderTopColor: card.color }}
          >
            <div className="mb-3 flex justify-center">{card.icon}</div>
            <p className="text-sm font-medium text-gray-200 mb-1">{card.title}</p>
            <p className="text-xs text-gray-500">{card.description}</p>
          </button>
        ))}
      </div>

      {/* Status */}
      <p className="mt-8 text-sm text-gray-500">
        2 个模型已就绪 · 开始对话吧
      </p>
    </div>
  );
}
