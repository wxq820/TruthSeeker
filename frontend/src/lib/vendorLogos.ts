// 预设厂商 logo 配置
export interface VendorLogo {
  vendor: string;
  name: string;
  logoUrl: string;
  fallbackBg: string; // 备用的背景色
}

export const VENDOR_LOGOS: VendorLogo[] = [
  {
    vendor: 'openai',
    name: 'OpenAI',
    logoUrl: 'https://upload.wikimedia.org/wikipedia/commons/thumb/0/04/ChatGPT_logo.svg/512px-ChatGPT_logo.svg.png',
    fallbackBg: '#10a37f',
  },
  {
    vendor: 'anthropic',
    name: 'Anthropic',
    logoUrl: 'https://upload.wikimedia.org/wikipedia/commons/thumb/7/78/Anthropic_logo.svg/512px-Anthropic_logo.svg.png',
    fallbackBg: '#d4a574',
  },
  {
    vendor: 'google',
    name: 'Google',
    logoUrl: 'https://upload.wikimedia.org/wikipedia/commons/thumb/2/2f/Google_2015_logo.svg/512px-Google_2015_logo.svg.png',
    fallbackBg: '#4285f4',
  },
  {
    vendor: 'gemini',
    name: 'Gemini',
    logoUrl: 'https://upload.wikimedia.org/wikipedia/commons/thumb/8/8a/Banana-Cross-Section.jpg/220px-Banana-Cross-Section.jpg',
    fallbackBg: '#4285f4',
  },
  {
    vendor: 'azure',
    name: 'Azure',
    logoUrl: 'https://upload.wikimedia.org/wikipedia/commons/thumb/a/a8/Microsoft_Azure_Logo.svg/512px-Microsoft_Azure_Logo.svg.png',
    fallbackBg: '#0078d4',
  },
  {
    vendor: 'deepseek',
    name: 'DeepSeek',
    logoUrl: 'https://cdn-icons-png.flaticon.com/512/5969/5969869.png',
    fallbackBg: '#000000',
  },
  {
    vendor: 'claude',
    name: 'Claude',
    logoUrl: 'https://upload.wikimedia.org/wikipedia/commons/thumb/7/78/Anthropic_logo.svg/512px-Anthropic_logo.svg.png',
    fallbackBg: '#d4a574',
  },
  {
    vendor: 'ollama',
    name: 'Ollama',
    logoUrl: 'https://ollama.com/public/ollama.png',
    fallbackBg: '#000000',
  },
  {
    vendor: 'groq',
    name: 'Groq',
    logoUrl: 'https://avatars.githubusercontent.com/u/117040106?s=200&v=4',
    fallbackBg: '#00a0d6',
  },
  {
    vendor: 'dashscope',
    name: '通义千问',
    logoUrl: 'https://img.alicdn.com/imgextra/i3/O1CN01Nb2UZZ1OdOOB6yD7j_!!6000000001370-55-tps-200-200.svg',
    fallbackBg: '#ff6a00',
  },
  {
    vendor: 'volcengine',
    name: '豆包',
    logoUrl: 'https://lf-bot-studio-resource.coze.cn/images/bot-avatar/e1d3411d6e6744ed99ba6a61d6c1e5c8.png',
    fallbackBg: '#ff6a00',
  },
  {
    vendor: 'mistral',
    name: 'Mistral',
    logoUrl: 'https://mistral.ai/images/logo.png',
    fallbackBg: '#000000',
  },
];

// 根据 vendor 查找 logo 配置
export function getVendorLogo(vendor: string): VendorLogo | undefined {
  const normalizedVendor = vendor.toLowerCase().trim();
  return VENDOR_LOGOS.find(
    (v) =>
      v.vendor.toLowerCase() === normalizedVendor ||
      v.name.toLowerCase().includes(normalizedVendor)
  );
}
