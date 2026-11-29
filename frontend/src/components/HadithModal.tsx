import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import type { SearchResult, Lang } from '../types';
import { GRADE_COLORS, BOOK_DISPLAY_NAMES } from '../constants';
import { useLanguage } from '../i18n/useLanguage';

interface HadithModalProps {
  result: SearchResult | null;
  rank?: number;
  lang: Lang;
  onClose: () => void;
}

const HadithModal = ({ result, rank, lang, onClose }: HadithModalProps) => {
  const { t } = useLanguage();

  const dialogRef = useRef<HTMLDialogElement>(null);
  const [copied, setCopied] = useState<{ id: number; ok: boolean } | null>(null);

  useEffect(() => {
    if (!result) return;
    const dialog = dialogRef.current;
    const previousOverflow = document.body.style.overflow;
    // Return focus to whatever opened the dialog (the result card) when it closes.
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialog?.showModal();
    document.body.style.overflow = 'hidden';
    return () => {
      dialog?.close();
      document.body.style.overflow = previousOverflow;
      opener?.focus();
    };
  }, [result]);

  if (!result) return null;

  const copy = async () => {
    const { hadith } = result;
    const text = [hadith.hadith_ar_text, hadith.hadith_en_text, `${hadith.book} ${hadith.reference}`]
      .filter(Boolean).join('\n\n');
    try {
      await navigator.clipboard.writeText(text);
      setCopied({ id: hadith.hadith_id, ok: true });
    } catch {
      setCopied({ id: hadith.hadith_id, ok: false });
    }
  };
  const copyState = copied?.id === result.hadith.hadith_id ? copied : null;

  const { hadith, score } = result;
  const gradeConfig = GRADE_COLORS[hadith.grade] ?? GRADE_COLORS['Unknown'];

  const getBookDisplayName = () => {
    const entry = BOOK_DISPLAY_NAMES[hadith.book];
    if (entry) return lang === 'ar' ? entry.ar : entry.en;
    return hadith.book;
  };

  return createPortal(
    <dialog
      ref={dialogRef}
      aria-label={getBookDisplayName()}
      onCancel={(event) => { event.preventDefault(); onClose(); }}
      className="fixed inset-0 m-auto w-[calc(100%-2rem)] max-w-4xl max-h-[90dvh] p-0 border-0 rounded-2xl bg-transparent backdrop:bg-black/60 backdrop:backdrop-blur-sm"
      onClick={(event) => {
        const bounds = event.currentTarget.getBoundingClientRect();
        if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) onClose();
      }}
    >
      <div
        className="bg-surface dark:bg-dark-surface rounded-2xl w-full max-h-[90dvh] overflow-y-auto shadow-2xl border border-outline dark:border-dark-outline animate-scale-in"
      >
        <div className="sticky top-0 bg-surface dark:bg-dark-surface border-b border-outline-variant dark:border-dark-outline-variant p-4 sm:p-5 flex items-center justify-between z-10">
          <div className="flex items-center gap-3 flex-wrap">
            {rank !== undefined && (
              <span className="text-2xl sm:text-3xl font-bold text-primary/50 dark:text-dark-primary/50">
                #{rank}
              </span>
            )}
            <div className="flex items-center gap-2 flex-wrap">
              <span
                className={`${gradeConfig.bg} ${gradeConfig.text} font-ui-label text-ui-caption px-2.5 py-0.5 rounded-full uppercase tracking-wide`}
              >
                {hadith.raw_grade}
              </span>
              <span className="font-ui-caption text-ui-caption text-on-surface-variant dark:text-dark-on-surface-variant">
                {getBookDisplayName()}
              </span>
            </div>
          </div>
          <div className="flex items-center gap-1 shrink-0">
            <button
              type="button"
              onClick={copy}
              aria-label={t('modal.copy')}
              title={t('modal.copy')}
              className="w-10 h-10 sm:w-12 sm:h-12 flex items-center justify-center rounded-full hover:bg-surface-container dark:hover:bg-dark-surface-container transition-colors text-on-surface-variant dark:text-dark-on-surface-variant"
            >
              <span aria-hidden="true" className="material-symbols-outlined text-2xl">{copyState?.ok ? 'check' : 'content_copy'}</span>
            </button>
            <span role="status" className="sr-only">{copyState ? t(copyState.ok ? 'modal.copied' : 'modal.copyFailed') : ''}</span>
            <button
              type="button"
              aria-label={t('modal.close')}
              onClick={onClose}
              className="w-10 h-10 sm:w-12 sm:h-12 flex items-center justify-center rounded-full hover:bg-surface-container dark:hover:bg-dark-surface-container transition-colors text-on-surface-variant dark:text-dark-on-surface-variant"
            >
              <span aria-hidden="true" className="material-symbols-outlined text-2xl sm:text-3xl">close</span>
            </button>
          </div>
        </div>

        <div className="p-4 sm:p-6 flex flex-col gap-5">
          <div className="flex flex-col gap-1.5 text-sm font-ui-caption text-on-surface-variant dark:text-dark-on-surface-variant">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="material-symbols-outlined text-[16px]">tag</span>
              <span>{t('results.reference')}: {hadith.reference}</span>
            </div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="material-symbols-outlined text-[16px]">bookmark</span>
              <span>{t('results.inBookRef')}: </span>
              <span className="font-ui-label text-ui-label px-3 py-1 bg-primary/10 dark:bg-dark-primary/10 border border-primary/30 dark:border-dark-primary/30 rounded-full text-primary dark:text-dark-primary">
                {hadith.in_book_reference}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <span className="material-symbols-outlined text-[16px]">speed</span>
              <span>{t('results.score')}: {score.toFixed(4)}</span>
            </div>
          </div>

          <div className="bg-surface-container-lowest dark:bg-dark-surface-container-lowest rounded-xl p-4 sm:p-5 border border-outline-variant dark:border-dark-outline-variant">
            <div className="mb-3">
              <span aria-hidden="true" className="material-symbols-outlined text-[16px] me-2 text-primary/60 dark:text-dark-primary/60">menu_book</span>
              <span dir={lang === 'ar' ? 'rtl' : 'ltr'} lang={lang} className="font-h1-hadith text-base sm:text-lg text-on-surface dark:text-dark-on-surface">
                {lang === 'ar' ? hadith.chapter_title_ar : hadith.chapter_title_en}
              </span>
            </div>
            {hadith.chapter_title_ar !== hadith.chapter_title_en && (
              <p
                className="font-h1-hadith text-sm text-on-surface-variant dark:text-dark-on-surface-variant mb-3"
                dir={lang === 'ar' ? 'ltr' : 'rtl'}
                lang={lang === 'ar' ? 'en' : 'ar'}
              >
                {lang === 'ar' ? hadith.chapter_title_en : hadith.chapter_title_ar}
              </p>
            )}
            <div className="h-px bg-outline-variant dark:bg-dark-outline-variant mb-4" />
            <p
              className="font-body-arabic text-xl sm:text-2xl text-on-surface dark:text-dark-on-surface leading-[2.3] py-2 mb-4"
              dir="rtl"
              lang="ar"
            >
              {hadith.hadith_ar_text}
            </p>
            <div className="h-px bg-outline-variant dark:bg-dark-outline-variant mb-4" />
            <p dir="ltr" lang="en" className="font-body-main text-xl sm:text-2xl text-on-surface dark:text-dark-on-surface leading-relaxed">
              {hadith.hadith_en_text}
            </p>
          </div>
        </div>
      </div>
    </dialog>, document.body
  );
};

export default HadithModal;
