// StreamingOutput component - Animated streaming text output

import { useEffect, useState } from 'react';

interface StreamingOutputProps {
  content: string;
  isComplete?: boolean;
}

export function StreamingOutput({ content, isComplete = false }: StreamingOutputProps) {
  const [displayedContent, setDisplayedContent] = useState('');

  useEffect(() => {
    // Simulate typing effect
    const timer = setTimeout(() => {
      setDisplayedContent(content);
    }, 100);

    return () => clearTimeout(timer);
  }, [content]);

  return (
    <div className="relative">
      <p className="text-sm text-gray-200 whitespace-pre-wrap">
        {displayedContent}
        {!isComplete && <span className="streaming-cursor">▊</span>}
      </p>
    </div>
  );
}
