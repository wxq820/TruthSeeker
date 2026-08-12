// ModelList component - Model queue management

import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { modelApi } from '../../lib/api';
import { useAppStore } from '../../store/appStore';
import { Check, X, GripVertical, Trash2, Settings, Plus } from 'lucide-react';
import { ModelConfigModal } from './ModelConfigModal';
import type { Model } from '../../types';

export function ModelList() {
  const queryClient = useQueryClient();
  const { setModelQueue, toggleModel } = useAppStore();

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [selectedModel, setSelectedModel] = useState<Model | null>(null);

  const { data: models, isLoading } = useQuery({
    queryKey: ['models'],
    queryFn: async () => {
      const data = await modelApi.list();
      setModelQueue(data);
      return data;
    },
  });

  const toggleMutation = useMutation({
    mutationFn: (modelId: string) => modelApi.toggle(modelId),
    onSuccess: (_, modelId) => {
      toggleModel(modelId);
      queryClient.invalidateQueries({ queryKey: ['models'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (modelId: string) => modelApi.delete(modelId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['models'] });
    },
  });

  const handleEditModel = (model: Model) => {
    setSelectedModel(model);
    setIsModalOpen(true);
  };

  const handleAddModel = () => {
    setSelectedModel(null);
    setIsModalOpen(true);
  };

  const handleModalClose = () => {
    setIsModalOpen(false);
    setSelectedModel(null);
  };

  const handleModalSave = () => {
    queryClient.invalidateQueries({ queryKey: ['models'] });
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <div className="w-6 h-6 border-2 border-primary border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  const enabledCount = models?.filter((m) => m.enable).length || 0;
  const totalCount = models?.length || 0;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="text-sm text-gray-400">模型队列</span>
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-500">
            {enabledCount}/{totalCount} 启用
          </span>
          <button
            onClick={handleAddModel}
            className="p-1.5 rounded-lg bg-primary/20 text-primary hover:bg-primary/30 transition-colors"
            title="添加模型"
          >
            <Plus size={14} />
          </button>
        </div>
      </div>

      <div className="space-y-2">
        {models?.map((model) => (
          <div
            key={model.id}
            className={`group flex items-center gap-2 p-3 rounded-lg border transition-colors cursor-pointer ${
              model.enable
                ? 'bg-accent-green/5 border-accent-green/30'
                : 'bg-dark-300 border-dark-500'
            }`}
            onClick={() => handleEditModel(model)}
          >
            {/* Drag Handle */}
            <div className="text-gray-600 cursor-grab opacity-0 group-hover:opacity-100 transition-opacity">
              <GripVertical size={14} />
            </div>

            {/* Enable Toggle */}
            <button
              onClick={(e) => {
                e.stopPropagation();
                toggleMutation.mutate(model.id);
              }}
              className={`w-8 h-5 rounded-full relative transition-colors ${
                model.enable ? 'bg-accent-green' : 'bg-dark-500'
              }`}
            >
              <span
                className={`absolute top-0.5 w-4 h-4 bg-white rounded-full transition-transform ${
                  model.enable ? 'left-3.5' : 'left-0.5'
                }`}
              />
            </button>

            {/* Model Info */}
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <p className="text-sm font-medium text-gray-200 truncate">
                  {model.display_name || model.vendor}
                </p>
                {model.display_name && (
                  <span className="px-1.5 py-0.5 text-[10px] bg-dark-500 text-gray-400 rounded">
                    {model.vendor}
                  </span>
                )}
              </div>
              <p className="text-xs text-gray-500 truncate">
                {model.model_name}
              </p>
            </div>

            {/* Status Icon */}
            {model.enable ? (
              <Check size={14} className="text-accent-green" />
            ) : (
              <X size={14} className="text-gray-500" />
            )}

            {/* Settings Icon */}
            <button
              onClick={(e) => {
                e.stopPropagation();
                handleEditModel(model);
              }}
              className="p-1 rounded hover:bg-dark-500 text-gray-400 hover:text-gray-200 transition-all"
              title="配置模型"
            >
              <Settings size={14} />
            </button>

            {/* Delete Button */}
            <button
              onClick={(e) => {
                e.stopPropagation();
                deleteMutation.mutate(model.id);
              }}
              className="p-1 rounded hover:bg-dark-500 text-gray-400 hover:text-accent-red transition-all"
              title="删除模型"
            >
              <Trash2 size={14} />
            </button>
          </div>
        ))}
      </div>

      {/* Empty State */}
      {models?.length === 0 && (
        <div className="text-center py-8 text-gray-500">
          <p className="text-sm">暂无模型配置</p>
          <p className="text-xs mt-1">点击上方按钮添加模型</p>
        </div>
      )}

      {/* Config Modal */}
      <ModelConfigModal
        model={selectedModel}
        isOpen={isModalOpen}
        onClose={handleModalClose}
        onSave={handleModalSave}
      />
    </div>
  );
}
