// D5: 段落级引用列表 —— 点击引用查看原文段落，未核实/冲突项视觉区分

import { useState } from 'react';
import { BookOpen, AlertTriangle, Scale } from 'lucide-react';
import { ragApi } from '../../lib/api';
import type { Citation } from '../../types';

interface CitationListProps {
  citations: Citation[];
}

export function CitationList({ citations }: CitationListProps) {
  const [active, setActive] = useState<Citation | null>(null);
  const [passage, setPassage] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  if (!citations.length) return null;

  const open = async (citation: Citation) => {
    setActive(citation);
    setPassage('');
    setError('');
    if (citation.kind !== 'ref') return;
    setLoading(true);
    try {
      const data = await ragApi.getPassage(citation.doc_id || '', citation.start_char || 0, citation.end_char || 0);
      setPassage(data.content);
    } catch (e) {
      setError(e instanceof Error ? e.message : '原文加载失败');
    } finally {
      setLoading(false);
    }
  };

  const style = (kind: Citation['kind']) => {
    if (kind === 'uncertain') return 'border-amber-500/40 text-amber-300 bg-amber-500/10';
    if (kind === 'conflict') return 'border-purple-500/40 text-purple-300 bg-purple-500/10';
    return 'border-dark-500 text-gray-300 bg-dark-300 hover:border-primary/50';
  };

  return (
    <div className="mt-2 space-y-2">
      <div className="flex flex-wrap gap-1.5">
        {citations.map((c, i) => (
          <button
            key={`${c.kind}-${i}`}
            type="button"
            onClick={() => void open(c)}
            className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] ${style(c.kind)}`}
            title={c.kind === 'ref' ? `${c.doc_id} > ${c.heading_path} (${c.start_char}-${c.end_char})` : c.text}
          >
            {c.kind === 'ref' ? <BookOpen size={11} /> : c.kind === 'conflict' ? <Scale size={11} /> : <AlertTriangle size={11} />}
            {c.kind === 'ref'
              ? `${c.doc_id} > ${c.heading_path || '全文'}`
              : c.kind === 'conflict' ? '冲突' : '未核实'}
          </button>
        ))}
      </div>
      {active && active.kind === 'ref' && (
        <div className="rounded-lg border border-dark-500 bg-dark-400 p-3 text-xs">
          <div className="mb-1 flex items-center justify-between text-gray-400">
            <span>{active.doc_id} · {active.heading_path || '全文'} · 字符 {active.start_char}–{active.end_char}</span>
            <button type="button" className="text-gray-400 hover:text-white" onClick={() => setActive(null)}>关闭</button>
          </div>
          {loading ? <p className="text-gray-400">加载中…</p>
            : error ? <p className="text-red-400">{error}</p>
            : <pre className="max-h-48 overflow-auto whitespace-pre-wrap font-sans text-gray-200">{passage}</pre>}
        </div>
      )}
      {active && active.kind !== 'ref' && (
        <div className={`rounded-lg border p-2 text-xs ${active.kind === 'conflict' ? 'border-purple-500/40 text-purple-200' : 'border-amber-500/40 text-amber-200'}`}>
          {active.kind === 'conflict' ? '规范冲突：' : '未核实：'}{active.text}
          <button type="button" className="ml-2 text-gray-400 hover:text-white" onClick={() => setActive(null)}>关闭</button>
        </div>
      )}
    </div>
  );
}
