// Logo 上传组件 - 支持用户自定义厂商 logo

import { useState, useRef } from 'react';
import { Upload, X, Image } from 'lucide-react';
import { useAppStore } from '../../store/appStore';
import { VENDOR_LOGOS, getVendorLogo } from '../../lib/vendorLogos';

interface LogoSettingsProps {
  vendor: string;
  onClose?: () => void;
}

export function LogoSettings({ vendor, onClose }: LogoSettingsProps) {
  const { customVendorLogos, setCustomVendorLogo, removeCustomVendorLogo } = useAppStore();
  const [previewUrl, setPreviewUrl] = useState<string | null>(customVendorLogos[vendor] || null);
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // 获取当前 logo 来源
  const presetLogo = getVendorLogo(vendor);
  const currentLogoUrl = customVendorLogos[vendor] || presetLogo?.logoUrl;

  const handleFileSelect = (file: File) => {
    if (!file.type.startsWith('image/')) {
      alert('请选择图片文件');
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      alert('图片大小不能超过 2MB');
      return;
    }

    const reader = new FileReader();
    reader.onload = (e) => {
      const url = e.target?.result as string;
      setPreviewUrl(url);
      setCustomVendorLogo(vendor, url);
    };
    reader.readAsDataURL(file);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFileSelect(file);
  };

  const handleRemove = () => {
    setPreviewUrl(null);
    removeCustomVendorLogo(vendor);
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <label className="text-sm font-medium text-gray-300">Logo 设置</label>
        {currentLogoUrl && (
          <button
            onClick={handleRemove}
            className="text-xs text-gray-500 hover:text-accent-red transition-colors"
          >
            恢复默认
          </button>
        )}
      </div>

      {/* 当前 Logo 预览 */}
      {currentLogoUrl && (
        <div className="flex items-center gap-3 p-2 bg-dark-400 rounded-lg">
          <img
            src={currentLogoUrl}
            alt={vendor}
            className="w-10 h-10 rounded-lg object-contain bg-white"
            onError={(e) => {
              (e.target as HTMLImageElement).src = 'https://via.placeholder.com/40?text=?';
            }}
          />
          <div className="flex-1 min-w-0">
            <p className="text-xs text-gray-400 truncate">
              {customVendorLogos[vendor] ? '自定义 logo' : '预设 logo'}
            </p>
            <p className="text-[10px] text-gray-500 truncate">{vendor}</p>
          </div>
        </div>
      )}

      {/* 上传区域 */}
      <div
        className={`relative border-2 border-dashed rounded-lg p-4 text-center transition-colors cursor-pointer ${
          isDragging
            ? 'border-primary bg-primary/10'
            : 'border-dark-500 hover:border-gray-500'
        }`}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="image/*"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) handleFileSelect(file);
          }}
        />
        {previewUrl ? (
          <div className="space-y-2">
            <img src={previewUrl} alt="Preview" className="w-16 h-16 mx-auto rounded-lg object-contain bg-white" />
            <p className="text-xs text-gray-500">点击或拖拽更换图片</p>
          </div>
        ) : (
          <div className="space-y-2">
            <Upload size={24} className="mx-auto text-gray-500" />
            <p className="text-sm text-gray-500">点击或拖拽上传图片</p>
            <p className="text-xs text-gray-600">支持 PNG, JPG, SVG (最大 2MB)</p>
          </div>
        )}
      </div>

      {/* 预设 logo 列表 */}
      <div className="space-y-2">
        <p className="text-xs text-gray-500">预设 logo (点击应用)</p>
        <div className="flex flex-wrap gap-2">
          {VENDOR_LOGOS.map((logo) => (
            <button
              key={logo.vendor}
              onClick={() => {
                setPreviewUrl(logo.logoUrl);
                setCustomVendorLogo(vendor, logo.logoUrl);
              }}
              className={`w-10 h-10 rounded-lg overflow-hidden border-2 transition-colors ${
                currentLogoUrl === logo.logoUrl
                  ? 'border-primary'
                  : 'border-transparent hover:border-gray-500'
              }`}
              title={logo.name}
            >
              <img
                src={logo.logoUrl}
                alt={logo.name}
                className="w-full h-full object-contain bg-white"
                onError={(e) => {
                  (e.target as HTMLImageElement).style.display = 'none';
                }}
              />
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
