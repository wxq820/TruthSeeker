// 预设厂商 logo 配置
// 图标来源（均已逐一验证 HTTP 200 + image/*）：
//   - LobeHub Icons: https://cdn.jsdelivr.net/npm/@lobehub/icons-static-svg@latest/icons/{name}.svg
//     （AI 厂商专业图标库，矢量图、品牌准确，color 后缀为品牌色版本）
//   - simple-icons: https://cdn.jsdelivr.net/npm/simple-icons@latest/icons/{name}.svg
//   - unavatar.io/github/{org}: 按组织名实时获取 GitHub 头像（补充 LobeHub 缺失的条目）
//   - 中转站等无品牌条目使用内联 SVG，避免误用其他厂商 logo
export interface VendorLogo {
  vendor: string;
  name: string;
  logoUrl: string;
  fallbackBg: string;
}

const LOBE = 'https://cdn.jsdelivr.net/npm/@lobehub/icons-static-svg@latest/icons';
const SI = 'https://cdn.jsdelivr.net/npm/simple-icons@latest/icons';
const AV = 'https://unavatar.io/github';

// 中转站通用图标（双向箭头），不指向任何真实厂商
const RELAY_ICON =
  "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%239ca3af' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M8 3 4 7l4 4'/%3E%3Cpath d='M4 7h16'/%3E%3Cpath d='m16 21 4-4-4-4'/%3E%3Cpath d='M20 17H4'/%3E%3C/svg%3E";

export const VENDOR_LOGOS: VendorLogo[] = [
  // ========== AI 大模型厂商 ==========
  {
    vendor: 'openai',
    name: 'OpenAI',
    logoUrl: `${SI}/openai.svg`,
    fallbackBg: '#10a37f',
  },
  {
    vendor: 'anthropic',
    name: 'Anthropic',
    logoUrl: `${SI}/anthropic.svg`,
    fallbackBg: '#c15f3c',
  },
  {
    vendor: 'claude',
    name: 'Claude',
    logoUrl: `${LOBE}/claude-color.svg`,
    fallbackBg: '#c15f3c',
  },
  {
    vendor: 'deepseek',
    name: 'DeepSeek',
    logoUrl: `${LOBE}/deepseek-color.svg`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'google',
    name: 'Google',
    logoUrl: `${SI}/google.svg`,
    fallbackBg: '#4285f4',
  },
  {
    vendor: 'gemini',
    name: 'Gemini',
    logoUrl: `${LOBE}/gemini-color.svg`,
    fallbackBg: '#4285f4',
  },
  {
    vendor: 'azure',
    name: 'Azure',
    logoUrl: `${LOBE}/azure-color.svg`,
    fallbackBg: '#0078d4',
  },
  {
    vendor: 'xai',
    name: 'xAI Grok',
    logoUrl: `${LOBE}/xai.svg`,
    fallbackBg: '#f97316',
  },
  {
    vendor: 'grok',
    name: 'Grok',
    logoUrl: `${LOBE}/grok.svg`,
    fallbackBg: '#f97316',
  },
  {
    vendor: 'groq',
    name: 'Groq',
    logoUrl: `${LOBE}/groq.svg`,
    fallbackBg: '#00a0d6',
  },
  {
    vendor: 'mistral',
    name: 'Mistral',
    logoUrl: `${LOBE}/mistral-color.svg`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'meta',
    name: 'Meta',
    logoUrl: `${LOBE}/meta-color.svg`,
    fallbackBg: '#0668E1',
  },
  {
    vendor: 'perplexity',
    name: 'Perplexity',
    logoUrl: `${LOBE}/perplexity-color.svg`,
    fallbackBg: '#20B5EE',
  },
  {
    vendor: 'cohere',
    name: 'Cohere',
    logoUrl: `${LOBE}/cohere-color.svg`,
    fallbackBg: '#2a6cf6',
  },
  {
    vendor: 'together',
    name: 'Together AI',
    logoUrl: `${LOBE}/together.svg`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'fireworksai',
    name: 'Fireworks AI',
    logoUrl: `${LOBE}/fireworks.svg`,
    fallbackBg: '#f97316',
  },
  {
    vendor: 'fireworks',
    name: 'Fireworks',
    logoUrl: `${LOBE}/fireworks.svg`,
    fallbackBg: '#f97316',
  },

  // ========== 国内厂商 ==========
  {
    vendor: 'dashscope',
    name: '通义千问',
    logoUrl: `${LOBE}/qwen-color.svg`,
    fallbackBg: '#ff6a00',
  },
  {
    vendor: 'volcengine',
    name: '豆包',
    logoUrl: `${LOBE}/doubao-color.svg`,
    fallbackBg: '#fe2c55',
  },
  {
    vendor: 'baidu',
    name: '百度',
    logoUrl: `${LOBE}/baidu-color.svg`,
    fallbackBg: '#2932e1',
  },
  {
    vendor: 'minimax',
    name: 'MiniMax',
    logoUrl: `${LOBE}/minimax-color.svg`,
    fallbackBg: '#00d4aa',
  },
  {
    vendor: 'moonshot',
    name: '月之暗面',
    logoUrl: `${LOBE}/moonshot.svg`,
    fallbackBg: '#5a80f4',
  },
  {
    vendor: 'kimi',
    name: 'Kimi',
    logoUrl: `${LOBE}/kimi-color.svg`,
    fallbackBg: '#5a80f4',
  },
  {
    vendor: 'zhipu',
    name: '智谱 GLM',
    logoUrl: `${LOBE}/zhipu-color.svg`,
    fallbackBg: '#3d8bfd',
  },
  {
    vendor: 'baichuan',
    name: '百川智能',
    logoUrl: `${LOBE}/baichuan-color.svg`,
    fallbackBg: '#2932e1',
  },

  // ========== 本地 / 开源模型 ==========
  {
    vendor: 'ollama',
    name: 'Ollama',
    logoUrl: `${LOBE}/ollama.svg`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'lmstudio',
    name: 'LM Studio',
    logoUrl: `${LOBE}/lmstudio.svg`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'jan',
    name: 'Jan',
    logoUrl: `${AV}/janhq`,
    fallbackBg: '#2dd4bf',
  },
  {
    vendor: 'anythingllm',
    name: 'AnythingLLM',
    logoUrl: `${AV}/Mintplex-Labs`,
    fallbackBg: '#6366f1',
  },
  {
    vendor: 'openwebui',
    name: 'Open WebUI',
    logoUrl: `${LOBE}/openwebui.svg`,
    fallbackBg: '#40c9c6',
  },
  {
    vendor: 'cherrystudio',
    name: 'Cherry Studio',
    logoUrl: `${LOBE}/cherrystudio.svg`,
    fallbackBg: '#f97316',
  },
  {
    vendor: 'lobehub',
    name: 'Lobe Chat',
    logoUrl: `${LOBE}/lobehub.svg`,
    fallbackBg: '#6366f1',
  },
  {
    vendor: 'librechat',
    name: 'LibreChat',
    logoUrl: `${AV}/LibreChat`,
    fallbackBg: '#6366f1',
  },
  {
    vendor: 'chatbox',
    name: 'Chatbox',
    logoUrl: `${AV}/chatboxai`,
    fallbackBg: '#10a37f',
  },
  {
    vendor: 'openchat',
    name: 'OpenChat',
    logoUrl: `${LOBE}/openchat.svg`,
    fallbackBg: '#10a37f',
  },
  {
    vendor: 'nvidia',
    name: 'NVIDIA NIM',
    logoUrl: `${LOBE}/nvidia-color.svg`,
    fallbackBg: '#76b900',
  },
  {
    vendor: 'huggingface',
    name: 'Hugging Face',
    logoUrl: `${LOBE}/huggingface-color.svg`,
    fallbackBg: '#ffc107',
  },
  {
    vendor: 'replicate',
    name: 'Replicate',
    logoUrl: `${LOBE}/replicate.svg`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'openrouter',
    name: 'OpenRouter',
    logoUrl: `${LOBE}/openrouter.svg`,
    fallbackBg: '#33c6f4',
  },
  {
    vendor: 'poe',
    name: 'Poe',
    logoUrl: `${LOBE}/poe.svg`,
    fallbackBg: '#000000',
  },

  // ========== AI 编程工具 ==========
  {
    vendor: 'cursor',
    name: 'Cursor',
    logoUrl: `${LOBE}/cursor.svg`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'windsurf',
    name: 'Windsurf',
    logoUrl: `${LOBE}/windsurf.svg`,
    fallbackBg: '#5a4cf5',
  },
  {
    vendor: 'githubcopilot',
    name: 'GitHub Copilot',
    logoUrl: `${LOBE}/githubcopilot.svg`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'copilot',
    name: 'Copilot',
    logoUrl: `${LOBE}/copilot.svg`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'coderabbit',
    name: 'CodeRabbit',
    logoUrl: `${SI}/coderabbit.svg`,
    fallbackBg: '#f97316',
  },
  {
    vendor: 'codestral',
    name: 'Codestral',
    logoUrl: `${AV}/mistralai`,
    fallbackBg: '#24a17b',
  },
  {
    vendor: 'opencode',
    name: 'OpenCode',
    logoUrl: `${LOBE}/opencode.svg`,
    fallbackBg: '#0091ff',
  },
  {
    vendor: 'aider',
    name: 'Aider',
    logoUrl: `${AV}/aider-chat`,
    fallbackBg: '#00d4aa',
  },

  // ========== AI Agent 框架 ==========
  {
    vendor: 'dify',
    name: 'Dify',
    logoUrl: `${LOBE}/dify.svg`,
    fallbackBg: '#00c7b7',
  },
  {
    vendor: 'fastgpt',
    name: 'FastGPT',
    logoUrl: `${LOBE}/fastgpt-color.svg`,
    fallbackBg: '#009688',
  },
  {
    vendor: 'langchain',
    name: 'LangChain',
    logoUrl: `${LOBE}/langchain.svg`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'llamaindex',
    name: 'LlamaIndex',
    logoUrl: `${LOBE}/llamaindex-color.svg`,
    fallbackBg: '#4f46e5',
  },
  {
    vendor: 'phidata',
    name: 'Phidata',
    logoUrl: `${LOBE}/phidata.svg`,
    fallbackBg: '#3b82f6',
  },
  {
    vendor: 'crewai',
    name: 'CrewAI',
    logoUrl: `${LOBE}/crewai.svg`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'autogen',
    name: 'AutoGen',
    logoUrl: `${AV}/FoundationAgents`,
    fallbackBg: '#0078d4',
  },
  {
    vendor: 'metagpt',
    name: 'MetaGPT',
    logoUrl: `${LOBE}/metagpt.svg`,
    fallbackBg: '#f97316',
  },
  {
    vendor: 'ragflow',
    name: 'RAGFlow',
    logoUrl: `${AV}/infiniflow`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'fastapi',
    name: 'FastAPI',
    logoUrl: `${SI}/fastapi.svg`,
    fallbackBg: '#009688',
  },
  {
    vendor: 'n8n',
    name: 'n8n',
    logoUrl: `${LOBE}/n8n.svg`,
    fallbackBg: '#ea4d89',
  },
  {
    vendor: 'make',
    name: 'Make',
    logoUrl: `${LOBE}/make.svg`,
    fallbackBg: '#000000',
  },

  // ========== 向量数据库 ==========
  {
    vendor: 'chroma',
    name: 'Chroma',
    logoUrl: `${AV}/chroma-core`,
    fallbackBg: '#f97316',
  },
  {
    vendor: 'chromadb',
    name: 'ChromaDB',
    logoUrl: `${AV}/chroma-core`,
    fallbackBg: '#f97316',
  },
  {
    vendor: 'milvus',
    name: 'Milvus',
    logoUrl: `${AV}/milvus-io`,
    fallbackBg: '#00d4aa',
  },
  {
    vendor: 'zilliz',
    name: 'Zilliz',
    logoUrl: `${AV}/zilliztech`,
    fallbackBg: '#00d4aa',
  },
  {
    vendor: 'weaviate',
    name: 'Weaviate',
    logoUrl: `${AV}/weaviate-io`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'pinecone',
    name: 'Pinecone',
    logoUrl: `${AV}/pinecone-io`,
    fallbackBg: '#f97316',
  },
  {
    vendor: 'typesense',
    name: 'Typesense',
    logoUrl: `${AV}/typesense`,
    fallbackBg: '#000000',
  },
  {
    vendor: 'elasticsearch',
    name: 'Elasticsearch',
    logoUrl: `${SI}/elasticsearch.svg`,
    fallbackBg: '#005571',
  },
  {
    vendor: 'meilisearch',
    name: 'Meilisearch',
    logoUrl: `${SI}/meilisearch.svg`,
    fallbackBg: '#ff5c00',
  },
  {
    vendor: 'qdrant',
    name: 'Qdrant',
    logoUrl: `${SI}/qdrant.svg`,
    fallbackBg: '#000000',
  },

  // ========== 中转站 ==========
  {
    vendor: 'siliconflow',
    name: 'SiliconFlow',
    logoUrl: `${AV}/siliconflowai`,
    fallbackBg: '#10b981',
  },
  {
    vendor: 'siliconcloud',
    name: 'SiliconCloud',
    logoUrl: `${AV}/siliconflowai`,
    fallbackBg: '#10b981',
  },
  {
    vendor: 'aijws',
    name: 'AIJWS 中转',
    logoUrl: RELAY_ICON,
    fallbackBg: '#6366f1',
  },
  {
    vendor: 'custom',
    name: '自定义中转',
    logoUrl: RELAY_ICON,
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
