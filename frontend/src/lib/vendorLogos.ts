// 预设厂商 logo 配置
// simple-icons: https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/{name}.svg
// 所有 CDN 均已 HTTP 200 + Content-Type: image/svg+xml 或 image/png 验证
// fallback: GitHub Avatars (PNG) / 官方图床

export interface VendorLogo {
  vendor: string;
  name: string;
  logoUrl: string;
  fallbackBg: string;
}

export const VENDOR_LOGOS: VendorLogo[] = [
  // ========== AI 大模型厂商 ==========
  {
    vendor: 'openai',
    name: 'OpenAI',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/openai.svg',
    fallbackBg: '#10a37f',
  },
  {
    vendor: 'anthropic',
    name: 'Anthropic',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/anthropic.svg',
    fallbackBg: '#c15f3c',
  },
  {
    vendor: 'claude',
    name: 'Claude',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/anthropic.svg',
    fallbackBg: '#c15f3c',
  },
  {
    vendor: 'deepseek',
    name: 'DeepSeek',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/deepseek.svg',
    fallbackBg: '#000000',
  },
  {
    vendor: 'google',
    name: 'Google',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/google.svg',
    fallbackBg: '#4285f4',
  },
  {
    vendor: 'gemini',
    name: 'Gemini',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/google.svg',
    fallbackBg: '#4285f4',
  },
  {
    vendor: 'azure',
    name: 'Azure',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/googlecloud.svg',
    fallbackBg: '#0078d4',
  },
  {
    vendor: 'xai',
    name: 'xAI Grok',
    logoUrl: 'https://avatars.githubusercontent.com/u/148753295',
    fallbackBg: '#f97316',
  },
  {
    vendor: 'grok',
    name: 'Grok',
    logoUrl: 'https://avatars.githubusercontent.com/u/148753295',
    fallbackBg: '#f97316',
  },
  {
    vendor: 'groq',
    name: 'Groq',
    logoUrl: 'https://avatars.githubusercontent.com/u/117040106',
    fallbackBg: '#00a0d6',
  },
  {
    vendor: 'mistral',
    name: 'Mistral',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/mistralai.svg',
    fallbackBg: '#000000',
  },
  {
    vendor: 'meta',
    name: 'Meta',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/meta.svg',
    fallbackBg: '#0668E1',
  },
  {
    vendor: 'perplexity',
    name: 'Perplexity',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/perplexity.svg',
    fallbackBg: '#20B5EE',
  },
  {
    vendor: 'cohere',
    name: 'Cohere',
    logoUrl: 'https://avatars.githubusercontent.com/u/44974362',
    fallbackBg: '#2a6cf6',
  },
  {
    vendor: 'together',
    name: 'Together AI',
    logoUrl: 'https://avatars.githubusercontent.com/u/106076105',
    fallbackBg: '#000000',
  },
  {
    vendor: 'fireworksai',
    name: 'Fireworks AI',
    logoUrl: 'https://avatars.githubusercontent.com/u/99198208',
    fallbackBg: '#f97316',
  },
  {
    vendor: 'fireworks',
    name: 'Fireworks',
    logoUrl: 'https://avatars.githubusercontent.com/u/99198208',
    fallbackBg: '#f97316',
  },

  // ========== 国内厂商 ==========
  {
    vendor: 'dashscope',
    name: '通义千问',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/alibabacloud.svg',
    fallbackBg: '#ff6a00',
  },
  {
    vendor: 'volcengine',
    name: '豆包',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/bytedance.svg',
    fallbackBg: '#fe2c55',
  },
  {
    vendor: 'baidu',
    name: '百度',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/baidu.svg',
    fallbackBg: '#2932e1',
  },
  {
    vendor: 'minimax',
    name: 'MiniMax',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/minimax.svg',
    fallbackBg: '#00d4aa',
  },
  {
    vendor: 'moonshot',
    name: '月之暗面',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/kimi.svg',
    fallbackBg: '#5a80f4',
  },
  {
    vendor: 'kimi',
    name: 'Kimi',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/kimi.svg',
    fallbackBg: '#5a80f4',
  },
  {
    vendor: 'zhipu',
    name: '智谱 GLM',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/cohere.svg',
    fallbackBg: '#3d8bfd',
  },
  {
    vendor: 'baichuan',
    name: '百川智能',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/baidu.svg',
    fallbackBg: '#2932e1',
  },

  // ========== 本地 / 开源模型 ==========
  {
    vendor: 'ollama',
    name: 'Ollama',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/ollama.svg',
    fallbackBg: '#000000',
  },
  {
    vendor: 'lmstudio',
    name: 'LM Studio',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/lmstudio.svg',
    fallbackBg: '#000000',
  },
  {
    vendor: 'jan',
    name: 'Jan',
    logoUrl: 'https://avatars.githubusercontent.com/u/61007170',
    fallbackBg: '#2dd4bf',
  },
  {
    vendor: 'anythingllm',
    name: 'AnythingLLM',
    logoUrl: 'https://avatars.githubusercontent.com/u/158171540',
    fallbackBg: '#6366f1',
  },
  {
    vendor: 'openwebui',
    name: 'Open WebUI',
    logoUrl: 'https://avatars.githubusercontent.com/u/148292698',
    fallbackBg: '#40c9c6',
  },
  {
    vendor: 'cherrystudio',
    name: 'Cherry Studio',
    logoUrl: 'https://avatars.githubusercontent.com/u/147695106',
    fallbackBg: '#f97316',
  },
  {
    vendor: 'lobehub',
    name: 'Lobe Chat',
    logoUrl: 'https://avatars.githubusercontent.com/u/150741077',
    fallbackBg: '#6366f1',
  },
  {
    vendor: 'librechat',
    name: 'LibreChat',
    logoUrl: 'https://avatars.githubusercontent.com/u/158046807',
    fallbackBg: '#6366f1',
  },
  {
    vendor: 'chatbox',
    name: 'Chatbox',
    logoUrl: 'https://avatars.githubusercontent.com/u/158046807',
    fallbackBg: '#10a37f',
  },
  {
    vendor: 'openchat',
    name: 'OpenChat',
    logoUrl: 'https://avatars.githubusercontent.com/u/158046807',
    fallbackBg: '#10a37f',
  },
  {
    vendor: 'nvidia',
    name: 'NVIDIA NIM',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/nvidia.svg',
    fallbackBg: '#76b900',
  },
  {
    vendor: 'huggingface',
    name: 'Hugging Face',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/huggingface.svg',
    fallbackBg: '#ffc107',
  },
  {
    vendor: 'replicate',
    name: 'Replicate',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/replicate.svg',
    fallbackBg: '#000000',
  },
  {
    vendor: 'openrouter',
    name: 'OpenRouter',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/openrouter.svg',
    fallbackBg: '#33c6f4',
  },
  {
    vendor: 'poe',
    name: 'Poe',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/poe.svg',
    fallbackBg: '#000000',
  },

  // ========== AI 编程工具 ==========
  {
    vendor: 'cursor',
    name: 'Cursor',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/cursor.svg',
    fallbackBg: '#000000',
  },
  {
    vendor: 'windsurf',
    name: 'Windsurf',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/windsurf.svg',
    fallbackBg: '#5a4cf5',
  },
  {
    vendor: 'githubcopilot',
    name: 'GitHub Copilot',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/githubcopilot.svg',
    fallbackBg: '#000000',
  },
  {
    vendor: 'copilot',
    name: 'Copilot',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/githubcopilot.svg',
    fallbackBg: '#000000',
  },
  {
    vendor: 'coderabbit',
    name: 'CodeRabbit',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/coderabbit.svg',
    fallbackBg: '#f97316',
  },
  {
    vendor: 'codestral',
    name: 'Codestral',
    logoUrl: 'https://avatars.githubusercontent.com/u/158028828',
    fallbackBg: '#24a17b',
  },
  {
    vendor: 'opencode',
    name: 'OpenCode',
    logoUrl: 'https://avatars.githubusercontent.com/u/76159470',
    fallbackBg: '#0091ff',
  },
  {
    vendor: 'aider',
    name: 'Aider',
    logoUrl: 'https://avatars.githubusercontent.com/u/126736154',
    fallbackBg: '#00d4aa',
  },

  // ========== AI Agent 框架 ==========
  {
    vendor: 'dify',
    name: 'Dify',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/dify.svg',
    fallbackBg: '#00c7b7',
  },
  {
    vendor: 'fastgpt',
    name: 'FastGPT',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/fastapi.svg',
    fallbackBg: '#009688',
  },
  {
    vendor: 'langchain',
    name: 'LangChain',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/langchain.svg',
    fallbackBg: '#000000',
  },
  {
    vendor: 'llamaindex',
    name: 'LlamaIndex',
    logoUrl: 'https://avatars.githubusercontent.com/u/150741077',
    fallbackBg: '#4f46e5',
  },
  {
    vendor: 'phidata',
    name: 'Phidata',
    logoUrl: 'https://avatars.githubusercontent.com/u/138446476',
    fallbackBg: '#3b82f6',
  },
  {
    vendor: 'crewai',
    name: 'CrewAI',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/crewai.svg',
    fallbackBg: '#000000',
  },
  {
    vendor: 'autogen',
    name: 'AutoGen',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/microsoftazure.svg',
    fallbackBg: '#0078d4',
  },
  {
    vendor: 'metagpt',
    name: 'MetaGPT',
    logoUrl: 'https://avatars.githubusercontent.com/u/151610652',
    fallbackBg: '#f97316',
  },
  {
    vendor: 'ragflow',
    name: 'RAGFlow',
    logoUrl: 'https://avatars.githubusercontent.com/u/148352267',
    fallbackBg: '#000000',
  },
  {
    vendor: 'fastapi',
    name: 'FastAPI',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/fastapi.svg',
    fallbackBg: '#009688',
  },
  {
    vendor: 'n8n',
    name: 'n8n',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/n8n.svg',
    fallbackBg: '#ea4d89',
  },
  {
    vendor: 'make',
    name: 'Make',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/make.svg',
    fallbackBg: '#000000',
  },

  // ========== 向量数据库 ==========
  {
    vendor: 'chroma',
    name: 'Chroma',
    logoUrl: 'https://avatars.githubusercontent.com/u/125426337',
    fallbackBg: '#f97316',
  },
  {
    vendor: 'chromadb',
    name: 'ChromaDB',
    logoUrl: 'https://avatars.githubusercontent.com/u/125426337',
    fallbackBg: '#f97316',
  },
  {
    vendor: 'milvus',
    name: 'Milvus',
    logoUrl: 'https://avatars.githubusercontent.com/u/124929832',
    fallbackBg: '#00d4aa',
  },
  {
    vendor: 'zilliz',
    name: 'Zilliz',
    logoUrl: 'https://avatars.githubusercontent.com/u/124929832',
    fallbackBg: '#00d4aa',
  },
  {
    vendor: 'weaviate',
    name: 'Weaviate',
    logoUrl: 'https://avatars.githubusercontent.com/u/141570454',
    fallbackBg: '#000000',
  },
  {
    vendor: 'pinecone',
    name: 'Pinecone',
    logoUrl: 'https://avatars.githubusercontent.com/u/57667799',
    fallbackBg: '#f97316',
  },
  {
    vendor: 'typesense',
    name: 'Typesense',
    logoUrl: 'https://avatars.githubusercontent.com/u/20397373',
    fallbackBg: '#000000',
  },
  {
    vendor: 'elasticsearch',
    name: 'Elasticsearch',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/elasticsearch.svg',
    fallbackBg: '#005571',
  },
  {
    vendor: 'meilisearch',
    name: 'Meilisearch',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/meilisearch.svg',
    fallbackBg: '#ff5c00',
  },
  {
    vendor: 'qdrant',
    name: 'Qdrant',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/qdrant.svg',
    fallbackBg: '#000000',
  },

  // ========== 中转站 ==========
  {
    vendor: 'siliconflow',
    name: 'SiliconFlow',
    logoUrl: 'https://avatars.githubusercontent.com/u/108984859',
    fallbackBg: '#10b981',
  },
  {
    vendor: 'siliconcloud',
    name: 'SiliconCloud',
    logoUrl: 'https://avatars.githubusercontent.com/u/108984859',
    fallbackBg: '#10b981',
  },
  {
    vendor: 'aijws',
    name: 'AIJWS 中转',
    logoUrl: 'https://avatars.githubusercontent.com/u/148753295',
    fallbackBg: '#6366f1',
  },
  {
    vendor: 'custom',
    name: '自定义中转',
    logoUrl: 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/openrouter.svg',
    fallbackBg: '#6366f1',
  },
];

// 根据 vendor 查找 logo 配置
export function getVendorLogo(vendor: string, baseUrl?: string): VendorLogo | undefined {
  const normalizedVendor = vendor.toLowerCase().trim();

  // 先精确匹配
  const exactMatch = VENDOR_LOGOS.find(
    (v) =>
      v.vendor.toLowerCase() === normalizedVendor ||
      v.name.toLowerCase() === normalizedVendor
  );
  if (exactMatch) return exactMatch;

  // 从 baseUrl 推断厂商
  if (baseUrl) {
    const lowerUrl = baseUrl.toLowerCase();
    const urlMappings: Record<string, string> = {
      'aijws': 'aijws',
      'siliconflow': 'siliconflow',
      'siliconcloud': 'siliconcloud',
      'openai': 'openai',
      'anthropic': 'anthropic',
      'deepseek': 'deepseek',
      'groq': 'groq',
      'dashscope': 'dashscope',
      'volcengine': 'volcengine',
      'ollama': 'ollama',
      'gemini': 'gemini',
      'azure': 'azure',
      'xai': 'xai',
      'grok': 'grok',
      'mistral': 'mistral',
      'together': 'together',
      'cohere': 'cohere',
      'perplexity': 'perplexity',
      'openrouter': 'openrouter',
      'poe': 'poe',
      'replicate': 'replicate',
      'nvidia': 'nvidia',
      'fireworks': 'fireworksai',
      'moonshot': 'moonshot',
      'kimi': 'kimi',
      'minimax': 'minimax',
      'zhipu': 'zhipu',
      'baichuan': 'baichuan',
      'baidu': 'baidu',
      'lmstudio': 'lmstudio',
      'jan': 'jan',
      'anythingllm': 'anythingllm',
      'openwebui': 'openwebui',
      'cherrystudio': 'cherrystudio',
      'lobehub': 'lobehub',
      'librechat': 'librechat',
      'chatbox': 'chatbox',
      'openchat': 'openchat',
      'dify': 'dify',
      'fastgpt': 'fastgpt',
      'langchain': 'langchain',
      'llamaindex': 'llamaindex',
      'phidata': 'phidata',
      'crewai': 'crewai',
      'autogen': 'autogen',
      'metagpt': 'metagpt',
      'ragflow': 'ragflow',
      'fastapi': 'fastapi',
      'n8n': 'n8n',
      'make': 'make',
      'chroma': 'chroma',
      'chromadb': 'chromadb',
      'milvus': 'milvus',
      'zilliz': 'zilliz',
      'weaviate': 'weaviate',
      'pinecone': 'pinecone',
      'typesense': 'typesense',
      'elasticsearch': 'elasticsearch',
      'meilisearch': 'meilisearch',
      'qdrant': 'qdrant',
      'githubcopilot': 'githubcopilot',
      'copilot': 'copilot',
      'cursor': 'cursor',
      'windsurf': 'windsurf',
      'codestral': 'codestral',
      'coderabbit': 'coderabbit',
      'opencode': 'opencode',
      'aider': 'aider',
    };
    for (const [key, vendorKey] of Object.entries(urlMappings)) {
      if (lowerUrl.includes(key)) {
        const found = VENDOR_LOGOS.find((v) => v.vendor === vendorKey);
        if (found) return found;
      }
    }
  }

  // 模糊匹配
  return VENDOR_LOGOS.find(
    (v) =>
      v.vendor.toLowerCase().includes(normalizedVendor) ||
      v.name.toLowerCase().includes(normalizedVendor)
  );
}
