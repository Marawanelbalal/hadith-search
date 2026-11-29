import { useRef } from 'react';
import Panel from '../Panel';
import { useLanguage } from '../../i18n/useLanguage';

export interface Evidence {
  text: string;
  start: number;
  end: number;
}

interface HadithTextPanelProps {
  text: string;
  book: string | null;
  evidence: Evidence | null;
  onEvidence: (evidence: Evidence | null) => void;
  readOnly: boolean;
}

/**
 * The narration, exactly as stored. Selecting words sets the supporting evidence; offsets are
 * measured against this same string, which the server checks again before saving.
 */
const HadithTextPanel = ({ text, book, evidence, onEvidence, readOnly }: HadithTextPanelProps) => {
  const { t } = useLanguage();
  const textRef = useRef<HTMLParagraphElement>(null);

  const captureSelection = () => {
    if (readOnly || !textRef.current) return;
    const selection = window.getSelection();
    if (!selection || selection.rangeCount === 0 || selection.isCollapsed) return;
    const range = selection.getRangeAt(0);
    if (!textRef.current.contains(range.startContainer) || !textRef.current.contains(range.endContainer)) return;
    const before = document.createRange();
    before.selectNodeContents(textRef.current);
    before.setEnd(range.startContainer, range.startOffset);
    let start = before.toString().length;
    let end = start + range.toString().length;
    while (start < end && /\s/.test(text[start])) start += 1;
    while (end > start && /\s/.test(text[end - 1])) end -= 1;
    if (end > start) onEvidence({ text: text.slice(start, end), start, end });
  };

  const parts = evidence && text.slice(evidence.start, evidence.end) === evidence.text
    ? [text.slice(0, evidence.start), text.slice(evidence.start, evidence.end), text.slice(evidence.end)]
    : null;

  return (
    <Panel title={t('item.narration')} actions={book ? (
      <span className="font-ui-caption text-ui-caption text-on-surface-variant dark:text-dark-on-surface-variant">
        {t('item.book')}: {book}
      </span>
    ) : undefined}>
      <p
        ref={textRef}
        dir="rtl"
        lang="ar"
        onMouseUp={captureSelection}
        onKeyUp={captureSelection}
        onTouchEnd={captureSelection}
        className="font-body-arabic text-[22px] leading-[2] text-on-surface dark:text-dark-on-surface select-text whitespace-pre-wrap"
      >
        {parts ? (
          <>
            {parts[0]}
            <mark className="bg-secondary-container dark:bg-dark-secondary-container text-inherit rounded px-0.5">{parts[1]}</mark>
            {parts[2]}
          </>
        ) : text}
      </p>
      {!readOnly && (
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <span className="font-ui-label font-semibold">{t('item.evidence')}:</span>
          {evidence ? (
            <>
              <span dir="rtl" lang="ar" className="font-body-arabic">«{evidence.text}»</span>
              <button type="button" onClick={() => onEvidence(null)} className="text-primary dark:text-dark-primary hover:underline">
                {t('item.clearEvidence')}
              </button>
            </>
          ) : (
            <span className="text-on-surface-variant dark:text-dark-on-surface-variant">{t('item.evidenceHint')}</span>
          )}
        </div>
      )}
    </Panel>
  );
};

export default HadithTextPanel;
