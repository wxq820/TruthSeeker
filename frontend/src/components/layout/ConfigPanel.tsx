// ConfigPanel component - Right configuration panel

import { useState, useEffect, useRef } from 'react';
import { X, GripVertical } from 'lucide-react';
import { useAppStore } from '../../store/appStore';
import { modelApi } from '../../lib/api';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';

interface SliderWithTooltipProps {
  label: string;
  min: number;
  max: number;
  step?: number;
  value: number;
  onChange: (value: number) => void;
  tooltipLabels?: string[];
  unit?: string;
  allowCustom?: boolean;
  customPlaceholder?: string;
}

function SliderWithTooltip({
  label,
  min,
  max,
  step = 1,
  value,
  onChange,
  tooltipLabels,
  unit = '',
  allowCustom = false,
  customPlaceholder,
}: SliderWithTooltipProps) {
  const [showTooltip, setShowTooltip] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [showCustomInput, setShowCustomInput] = useState(false);
  const [customValue, setCustomValue] = useState('');
  const sliderRef = useRef<HTMLInputElement>(null);

  const percentage = ((value - min) / (max - min)) * 100;

  // 显示的文本
  const displayText = tooltipLabels
    ? tooltipLabels[value - min] || `${value}${unit}`
    : `${value}${unit}`;

  const handleSliderChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const newValue = parseInt(e.target.value);
    onChange(newValue);

    if (newValue >= max && allowCustom) {
      setShowCustomInput(true);
      setCustomValue(String(newValue));
    } else {
      setShowCustomInput(false);
    }
  };

  const handleCustomSubmit = () => {
    const num = parseInt(customValue);
    if (!isNaN(num) && num > 0) {
      onChange(num);
    }
    setShowCustomInput(false);
  };

  const handleCustomBlur = () => {
    if (customValue.trim()) {
      handleCustomSubmit();
    } else {
      setShowCustomInput(false);
    }
  };

  // 拖动时显示 tooltip
  const handleMouseDown = () => {
    setIsDragging(true);
    setShowTooltip(true);
  };

  const handleMouseUp = () => {
    setIsDragging(false);
    if (!showCustomInput) {
      setTimeout(() => setShowTooltip(false), 1000);
    }
  };

  // 滑块轨道填充效果
  const trackStyle = {
    background: `linear-gradient(to right, #6366f1 0%, #6366f1 ${percentage}%, #374151 ${percentage}%, #374151 100%)`,
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-1">
        <label className="text-sm text-gray-400">{label}</label>
        {(showTooltip || isDragging || showCustomInput) && !showCustomInput && (
          <span className="text-xs text-primary font-medium animate-pulse">
            {displayText}
          </span>
        )}
      </div>

      <div className="relative">
        <input
          ref={sliderRef}
          type="range"
          min={min}
          max={max}
          step={step}
          value={value}
          onChange={handleSliderChange}
          onMouseDown={handleMouseDown}
          onMouseUp={handleMouseUp}
          onTouchStart={handleMouseDown}
          onTouchEnd={handleMouseUp}
          onMouseLeave={() => !isDragging && setShowTooltip(false)}
          className="w-full h-2 bg-dark-400 rounded-lg appearance-none cursor-pointer"
          style={trackStyle}
        />

        <style>{`
          input[type="range"]::-webkit-slider-thumb {
            -webkit-appearance: none;
            width: 14px;
            height: 14px;
            border-radius: 50%;
            background: white;
            cursor: pointer;
            box-shadow: 0 1px 3px rgba(0,0,0,0.3);
            transition: transform 0.15s;
          }
          input[type="range"]::-webkit-slider-thumb:hover {
            transform: scale(1.1);
          }
          input[type="range"]::-moz-range-thumb {
            width: 14px;
            height: 14px;
            border-radius: 50%;
            background: white;
            cursor: pointer;
            border: none;
            box-shadow: 0 1px 3px rgba(0,0,0,0.3);
          }
        `}</style>
      </div>

      {/* 自定义输入框 */}
      {showCustomInput && (
        <div className="mt-2 flex items-center gap-2 animate-fadeIn">
          <input
            type="number"
            value={customValue}
            onChange={(e) => setCustomValue(e.target.value)}
            onBlur={handleCustomBlur}
            onKeyDown={(e) => e.key === 'Enter' && handleCustomSubmit()}
            placeholder={customPlaceholder || '输入数值'}
            className="flex-1 px-2 py-1 text-sm bg-dark-300 border border-primary/50 rounded text-gray-200 focus:outline-none focus:border-primary"
            autoFocus
          />
          <button
            onClick={handleCustomSubmit}
            className="px-2 py-1 text-xs bg-primary/20 text-primary rounded hover:bg-primary/30"
          >
            确认
          </button>
          <button
            onClick={() => {
              setShowCustomInput(false);
              setShowTooltip(false);
            }}
            className="px-2 py-1 text-xs text-gray-400 hover:text-gray-200"
          >
            取消
          </button>
        </div>
      )}

      {/* 显示当前值 */}
      {!showCustomInput && (
        <p className="text-xs text-gray-500 mt-1">
          当前: {displayText}
        </p>
      )}
    </div>
  );
}

// 拖动排序的模型项
interface DraggableModelItemProps {
  model: {
    id: string;
    vendor: string;
    model_name: string;
    display_name?: string;
    enable: boolean;
    sort_index: number;
  };
  index: number;
  totalEnabled: number;
  onToggle: (id: string) => void;
  onDragStart: (e: React.DragEvent, index: number) => void;
  onDragOver: (e: React.DragEvent, index: number) => void;
  onDragEnd: () => void;
  isDragging: boolean;
  isDragOver: boolean;
}

function DraggableModelItem({
  model,
  index,
  totalEnabled,
  onToggle,
  onDragStart,
  onDragOver,
  onDragEnd,
  isDragging,
  isDragOver,
}: DraggableModelItemProps) {
  // 显示序号：启用的模型显示 1, 2, 3...，禁用的显示 ...
  const displayNumber = model.enable
    ? index + 1
    : null;

  return (
    <div
      draggable
      onDragStart={(e) => onDragStart(e, index)}
      onDragOver={(e) => onDragOver(e, index)}
      onDragEnd={onDragEnd}
      className={`flex items-center gap-2 p-2 rounded-md border transition-all cursor-grab active:cursor-grabbing ${
        isDragging
          ? 'opacity-50 scale-95'
          : isDragOver
          ? 'border-primary bg-primary/10'
          : model.enable
          ? 'border-accent-green/50 bg-accent-green/5 hover:bg-accent-green/10'
          : 'border-dark-500 bg-dark-300 hover:bg-dark-400'
      }`}
    >
      {/* 拖动手柄 */}
      <GripVertical size={14} className="text-gray-500 flex-shrink-0" />

      {/* 序号 */}
      <span className={`w-5 h-5 rounded-full flex items-center justify-center text-xs font-medium flex-shrink-0 ${
        model.enable ? 'bg-accent-green/20 text-accent-green' : 'bg-dark-500 text-gray-500'
      }`}>
        {displayNumber ?? '·'}
      </span>

      {/* 模型信息 */}
      <div className="flex-1 min-w-0">
        <p className="text-sm text-gray-200 truncate">
          {model.display_name || model.vendor}
        </p>
        <p className="text-xs text-gray-500 truncate">
          {model.model_name}
        </p>
      </div>

      {/* 启用开关 */}
      <button
        onClick={(e) => {
          e.stopPropagation();
          onToggle(model.id);
        }}
        className={`w-8 h-5 rounded-full relative transition-colors flex-shrink-0 ${
          model.enable ? 'bg-accent-green' : 'bg-dark-500'
        }`}
      >
        <span
          className={`absolute top-0.5 w-4 h-4 bg-white rounded-full transition-transform ${
            model.enable ? 'left-3.5' : 'left-0.5'
          }`}
        />
      </button>
    </div>
  );
}

export function ConfigPanel() {
  const queryClient = useQueryClient();
  const { rightPanelOpen, toggleRightPanel, modelQueue, setModelQueue, debateRounds, setDebateRounds } = useAppStore();

  // 辩论设置
  const [temperature, setTemperature] = useState(70);
  const [maxTokens, setMaxTokens] = useState(2048);

  // 拖动排序状态
  const [draggedIndex, setDraggedIndex] = useState<number | null>(null);
  const [dragOverIndex, setDragOverIndex] = useState<number | null>(null);
  const [localModelQueue, setLocalModelQueue] = useState(modelQueue);

  // 辩论轮数提示
  const roundLabels = ['', '1 轮（快速）', '2 轮', '3 轮（推荐）', '4 轮', '5 轮（完整）'];

  // 温度提示
  const tempLabels: string[] = [];
  for (let i = 0; i <= 100; i += 10) {
    if (i === 0) tempLabels.push('0 - 精确');
    else if (i === 50) tempLabels.push('0.5 - 平衡');
    else if (i === 90) tempLabels.push('0.9 - 创造');
    else if (i === 100) tempLabels.push('1.0 - 随机');
    else tempLabels.push('');
  }

  // Fetch models: 单一数据源由 React Query 管理
  // staleTime: 0 避免 5min 缓存导致拿不到最新数据
  useQuery({
    queryKey: ['models'],
    queryFn: async () => {
      const models = await modelApi.list();
      setModelQueue(models);
      setLocalModelQueue(models);
      return models;
    },
    enabled: rightPanelOpen,
    staleTime: 0,
  });

  // 批量重排序 mutation: 原子化持久化,避免并发竞态
  const reorderMutation = useMutation({
    mutationFn: (order: { id: string; sort_index: number }[]) => modelApi.reorder(order),
    onSuccess: (serverModels) => {
      setLocalModelQueue(serverModels);
      setModelQueue(serverModels);
      queryClient.invalidateQueries({ queryKey: ['models'] });
    },
    onError: (err) => {
      console.error('Failed to persist reorder:', err);
      // 回滚: 从 store 拿当前状态
      setLocalModelQueue(modelQueue);
    },
  });

  // 切换启用 mutation
  const toggleMutation = useMutation({
    mutationFn: (modelId: string) => modelApi.toggle(modelId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['models'] });
    },
  });

  if (!rightPanelOpen) return null;

  const handleToggleModel = (modelId: string) => {
    // 乐观更新本地
    setLocalModelQueue((prev) =>
      prev.map((m) => (m.id === modelId ? { ...m, enable: !m.enable } : m))
    );
    toggleMutation.mutate(modelId);
  };

  // 按启用状态排序：启用的排前面
  const sortedModels = [...localModelQueue].sort((a, b) => {
    if (a.enable !== b.enable) {
      return a.enable ? -1 : 1;
    }
    return (a.sort_index || 0) - (b.sort_index || 0);
  });

  // 统计启用的模型数量
  const enabledCount = sortedModels.filter(m => m.enable).length;

  // 拖动处理
  const handleDragStart = (e: React.DragEvent, index: number) => {
    setDraggedIndex(index);
    try { e.dataTransfer.setData('text/plain', String(index)); } catch { /* ignore */ }
    e.dataTransfer.effectAllowed = 'move';
  };

  const handleDragOver = (e: React.DragEvent, index: number) => {
    e.preventDefault();
    setDragOverIndex(index);
  };

  const handleDragEnd = () => {
    const from = draggedIndex;
    const to = dragOverIndex;
    setDraggedIndex(null);
    setDragOverIndex(null);

    if (from === null || to === null || from === to) return;

    // 在视觉顺序（启用优先 + sort_index）上 splice
    const current = [...sortedModels];
    const [moved] = current.splice(from, 1);
    current.splice(to, 0, moved);

    // 重新编号启用的模型（disabled 保持原 sort_index）
    let enabledIdx = 1;
    const order: { id: string; sort_index: number }[] = [];
    const newQueue = localModelQueue.map((m) => ({ ...m }));
    for (const item of current) {
      const target = newQueue.find((x) => x.id === item.id);
      if (!target || !target.enable) continue;
      target.sort_index = enabledIdx;
      order.push({ id: target.id, sort_index: enabledIdx });
      enabledIdx++;
    }

    // 乐观更新
    setLocalModelQueue(newQueue);
    setModelQueue(newQueue);

    // 原子化持久化（一次 POST,后端保证一致性,无并发竞态）
    reorderMutation.mutate(order);
  };

  return (
    <div className="w-[280px] min-w-[280px] h-[calc(100vh-36px)] bg-dark-100 border-l border-dark-500 flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-dark-500">
        <h3 className="text-sm font-semibold text-gray-200">配置</h3>
        <button
          onClick={toggleRightPanel}
          className="w-6 h-6 flex items-center justify-center rounded-sm hover:bg-dark-400 text-gray-400 hover:text-gray-200 transition-colors"
          title="关闭面板"
        >
          <X size={14} />
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4 space-y-6">
        {/* Debate Settings */}
        <section>
          <h4 className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-3">
            辩论设置
          </h4>
          <div className="space-y-3">
            <SliderWithTooltip
              label="辩论轮数"
              min={1}
              max={5}
              value={debateRounds}
              onChange={setDebateRounds}
              tooltipLabels={roundLabels}
              allowCustom={true}
              customPlaceholder="输入轮数"
            />
          </div>
        </section>

        {/* Generation Parameters */}
        <section>
          <h4 className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-3">
            生成参数
          </h4>
          <div className="space-y-4">
            {/* 温度说明 */}
            <div className="p-2 bg-dark-300/50 rounded-lg text-xs text-gray-500">
              <p className="text-gray-400 font-medium mb-1">温度</p>
              <p>控制输出的随机性。较低值更确定，较高值更有创意。</p>
            </div>
            <SliderWithTooltip
              label="温度"
              min={0}
              max={100}
              value={temperature}
              onChange={setTemperature}
              unit=""
              tooltipLabels={tempLabels}
            />

            {/* 最大 Tokens 说明 */}
            <div className="p-2 bg-dark-300/50 rounded-lg text-xs text-gray-500">
              <p className="text-gray-400 font-medium mb-1">最大 Tokens</p>
              <p>限制单次回复的最大长度（1 Token ≈ 0.75 个汉字）。</p>
            </div>
            <SliderWithTooltip
              label="最大 Tokens"
              min={512}
              max={4096}
              step={256}
              value={maxTokens}
              onChange={setMaxTokens}
              unit=" T"
              allowCustom={true}
              customPlaceholder="输入 Token 数"
            />
          </div>
        </section>

        {/* Model Queue */}
        <section>
          <h4 className="text-xs font-medium text-gray-500 uppercase tracking-wide mb-3">
            模型队列
            <span className="ml-1 text-primary/70 text-[10px]">（拖动排序）</span>
            <span className="ml-2 text-gray-600 text-[10px]">
              {enabledCount} 个启用
            </span>
          </h4>
          <div className="space-y-2">
            {sortedModels.map((model, index) => (
              <DraggableModelItem
                key={model.id}
                model={model}
                index={index}
                totalEnabled={enabledCount}
                onToggle={handleToggleModel}
                onDragStart={handleDragStart}
                onDragOver={handleDragOver}
                onDragEnd={handleDragEnd}
                isDragging={draggedIndex === index}
                isDragOver={dragOverIndex === index}
              />
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
