import type { ReactNode } from 'react';

/**
 * A deliberately small Markdown renderer for admin-written guidelines: headings, paragraphs,
 * bullet and numbered lists, and **bold**. Everything is rendered as text, never as HTML.
 */
const inline = (text: string): ReactNode[] =>
  text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith('**') && part.endsWith('**') && part.length > 4 ? <strong key={i}>{part.slice(2, -2)}</strong> : part);

const Markdown = ({ source }: { source: string }) => {
  const blocks: ReactNode[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;
  let paragraph: string[] = [];

  const flushParagraph = () => {
    if (paragraph.length) blocks.push(<p key={blocks.length}>{inline(paragraph.join(' '))}</p>);
    paragraph = [];
  };
  const flushList = () => {
    if (!list) return;
    const items = list.items.map((item, i) => <li key={i}>{inline(item)}</li>);
    blocks.push(list.ordered
      ? <ol key={blocks.length} className="list-decimal ps-6 flex flex-col gap-1">{items}</ol>
      : <ul key={blocks.length} className="list-disc ps-6 flex flex-col gap-1">{items}</ul>);
    list = null;
  };

  for (const raw of source.split(/\r?\n/)) {
    const line = raw.trim();
    const heading = /^(#{1,3})\s+(.*)$/.exec(line);
    const bullet = /^[-*]\s+(.*)$/.exec(line);
    const numbered = /^\d+[.)]\s+(.*)$/.exec(line);
    if (!line) {
      flushParagraph();
      flushList();
    } else if (heading) {
      flushParagraph();
      flushList();
      const level = heading[1].length;
      const className = level === 1 ? 'text-xl font-semibold' : 'text-lg font-semibold';
      blocks.push(level === 1
        ? <h2 key={blocks.length} className={className}>{inline(heading[2])}</h2>
        : <h3 key={blocks.length} className={className}>{inline(heading[2])}</h3>);
    } else if (bullet || numbered) {
      flushParagraph();
      const ordered = Boolean(numbered);
      if (list && list.ordered !== ordered) flushList();
      if (!list) list = { ordered, items: [] };
      list.items.push((bullet ?? numbered)![1]);
    } else {
      flushList();
      paragraph.push(line);
    }
  }
  flushParagraph();
  flushList();
  return <div className="flex flex-col gap-3 leading-relaxed">{blocks}</div>;
};

export default Markdown;
