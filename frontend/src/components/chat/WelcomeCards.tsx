// WelcomeCards component - Empty state with feature cards

import { Brain, GitCompareArrows, FileText, Code2 } from 'lucide-react';

interface CardData {
  icon: React.ReactNode;
  color: string;
  title: string;
  description: string;
}

const cards: CardData[] = [
  {
    icon: <Brain size={24} />,
    color: '#4A90D9',
    title: '深度分析',
    description: '复杂问题的多角度拆解',
  },
  {
    icon: <GitCompareArrows size={24} />,
    color: '#BF5AF2',
    title: '辩论求真',
    description: '多模型交叉验证观点',
  },
  {
    icon: <FileText size={24} />,
    color: '#34C759',
    title: '文案优化',
    description: '文章逻辑与表达润色',
  },
  {
    icon: <Code2 size={24} />,
    color: '#FF9500',
    title: '代码审查',
    description: '代码质量与最佳实践',
  },
];

export function WelcomeCards() {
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
