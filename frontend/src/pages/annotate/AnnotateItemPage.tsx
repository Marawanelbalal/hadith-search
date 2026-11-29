import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { annotateApi, type AnnotationItem } from '../../api/research';
import { isAbort } from '../../api/client';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import { useActiveTime } from '../../hooks/useActiveTime';
import ErrorBanner from '../../components/ErrorBanner';
import LoadingSpinner from '../../components/LoadingSpinner';
import Panel from '../../components/Panel';
import ProgressBar from '../../components/ProgressBar';
import QueryRubricPanel from '../../components/annotate/QueryRubricPanel';
import HadithTextPanel, { type Evidence } from '../../components/annotate/HadithTextPanel';
import GradeControls from '../../components/annotate/GradeControls';
import { choiceFromKey, choiceFromLabel, needsEvidence, toLabelInput, type Choice } from '../../components/annotate/choices';

const button = 'px-4 py-2 rounded-lg border border-outline-variant dark:border-dark-outline-variant hover:bg-surface-container dark:hover:bg-dark-surface-container disabled:opacity-40';

const AnnotateItemPage = () => {
  const { roundId, assignmentId } = useParams();
  const navigate = useNavigate();
  const { t, isRTL } = useLanguage();
  const id = Number(assignmentId);
  const [item, setItem] = useState<AnnotationItem | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [choice, setChoice] = useState<Choice | null>(null);
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [finished, setFinished] = useState(false);
  const takeActiveTime = useActiveTime(id);

  useEffect(() => {
    const controller = new AbortController();
    setItem(null);
    setLoadError(null);
    setSaveError(null);
    setFinished(false);
    annotateApi.item(id, controller.signal).then((data) => {
      if (!data.onboarded && data.round_status === 'open') {
        navigate(`/dev/annotate/${data.round_id}/onboarding`, { replace: true });
        return;
      }
      setItem(data);
      setChoice(choiceFromLabel(data.label));
      const label = data.label;
      setEvidence(label?.evidence_text && label.evidence_start !== null && label.evidence_end !== null
        ? { text: label.evidence_text, start: label.evidence_start, end: label.evidence_end } : null);
      setNotes(label?.notes ?? '');
    }).catch((err: unknown) => {
      if (!isAbort(err)) setLoadError(describeError(err, t));
    });
    return () => controller.abort();
  }, [id, navigate, t]);

  const readOnly = !item || item.round_status !== 'open';
  const missingEvidence = needsEvidence(choice) && !evidence;

  const goTo = useCallback((target: number | null) => {
    if (target) navigate(`/dev/annotate/${roundId}/item/${target}`);
  }, [navigate, roundId]);

  const save = useCallback(async () => {
    if (!item || readOnly || !choice || saving || missingEvidence) return;
    setSaving(true);
    setSaveError(null);
    try {
      const result = await annotateApi.save(item.assignment_id, {
        ...toLabelInput(choice),
        evidence_text: needsEvidence(choice) ? evidence?.text : null,
        evidence_start: needsEvidence(choice) ? evidence?.start : null,
        evidence_end: needsEvidence(choice) ? evidence?.end : null,
        notes: notes.trim() || null,
        active_ms_delta: takeActiveTime(),
      });
      if (result.next_todo_id) goTo(result.next_todo_id);
      else setFinished(true);
    } catch (err) {
      setSaveError(describeError(err, t));  // the draft stays on screen for a retry
    } finally {
      setSaving(false);
    }
  }, [item, readOnly, choice, saving, missingEvidence, evidence, notes, takeActiveTime, goTo, t]);

  const clear = async () => {
    if (!item || readOnly) return;
    try {
      await annotateApi.clear(item.assignment_id);
      setChoice(null);
      setEvidence(null);
      setNotes('');
    } catch (err) {
      setSaveError(describeError(err, t));
    }
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!item || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
      const target = e.target as HTMLElement | null;
      if (target && (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))) return;
      // Enter on a focused button or link activates that control, not "save".
      if (e.key === 'Enter' && target && ['BUTTON', 'A'].includes(target.tagName)) return;
      const picked = choiceFromKey(e.key);
      if (picked && !readOnly) {
        setChoice(picked);
      } else if (e.key === 'Enter') {
        e.preventDefault();
        save();
      } else if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
        // Arrows follow reading direction: in Arabic the next item is to the left.
        const forward = (e.key === 'ArrowRight') !== isRTL;
        goTo(forward ? item.next_id : item.previous_id);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [item, readOnly, save, goTo, isRTL]);

  if (loadError) return <main className="max-w-3xl mx-auto w-full p-6"><ErrorBanner message={loadError} /></main>;
  if (!item) return <div className="flex justify-center py-16"><LoadingSpinner /></div>;

  if (finished) {
    return (
      <main className="max-w-2xl mx-auto w-full p-6 flex flex-col gap-4 text-center">
        <h1 className="font-display-lg text-display-lg text-primary dark:text-dark-primary">{t('item.finishedTitle')}</h1>
        <p>{t('item.finishedBody')}</p>
        <div className="flex justify-center gap-3">
          <Link className={button} to={`/dev/annotate/${roundId}/items?status=unresolved`}>{t('item.reviewUnresolved')}</Link>
          <Link className={button} to="/dev/annotate">{t('item.backToRounds')}</Link>
        </div>
      </main>
    );
  }

  return (
    <main className="flex-grow w-full max-w-5xl mx-auto px-4 sm:px-6 py-6 flex flex-col gap-5 page-enter">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link to={`/dev/annotate/${roundId}/items`} className="text-primary dark:text-dark-primary hover:underline">
          {t('item.list')}
        </Link>
        <span className="font-ui-label">{t('item.position', { position: item.position + 1, total: item.total })}</span>
      </div>
      <ProgressBar done={item.done} total={item.total} label={t('annotate.progress', { done: item.done, total: item.total })} />
      {readOnly && <p role="status" className="p-3 rounded-lg bg-surface-container dark:bg-dark-surface-container">{t('item.closed')}</p>}

      <QueryRubricPanel item={item} />
      <HadithTextPanel text={item.text} book={item.book} evidence={evidence} onEvidence={setEvidence} readOnly={readOnly} />

      <Panel title={t('item.grade')}>
        <GradeControls value={choice} onChange={setChoice} disabled={readOnly} />
        {missingEvidence && <p role="status" className="text-sm text-error dark:text-dark-error">{t('item.evidenceHint')}</p>}
        <label className="flex flex-col gap-1">
          <span className="font-ui-label">{t('item.notes')}</span>
          <textarea
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            disabled={readOnly}
            maxLength={2000}
            rows={2}
            dir="auto"
            className="px-3 py-2 rounded-lg border border-outline dark:border-dark-outline bg-surface dark:bg-dark-surface"
          />
        </label>
        {saveError && (
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex-1"><ErrorBanner message={`${t('item.saveFailed')} (${saveError})`} onDismiss={() => setSaveError(null)} /></div>
            <button type="button" className={button} onClick={save}>{t('item.retry')}</button>
          </div>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={save}
            disabled={readOnly || !choice || saving || missingEvidence}
            className="px-5 py-2.5 rounded-lg bg-primary dark:bg-dark-primary text-on-primary dark:text-dark-on-primary font-semibold disabled:opacity-40"
          >
            {saving ? t('item.saving') : t('item.save')}
          </button>
          {item.label && !readOnly && <button type="button" className={button} onClick={clear}>{t('item.clear')}</button>}
        </div>
      </Panel>

      <nav className="flex flex-wrap justify-between gap-3" aria-label={t('item.list')}>
        <button type="button" className={button} disabled={!item.previous_id} onClick={() => goTo(item.previous_id)}>{t('item.previous')}</button>
        <div className="flex gap-3">
          <button type="button" className={button} disabled={!item.next_todo_id} onClick={() => goTo(item.next_todo_id)}>{t('item.nextTodo')}</button>
          <button type="button" className={button} disabled={!item.next_id} onClick={() => goTo(item.next_id)}>{t('item.next')}</button>
        </div>
      </nav>
      <p className="font-ui-caption text-ui-caption text-on-surface-variant dark:text-dark-on-surface-variant">{t('onboarding.keys')}</p>
    </main>
  );
};

export default AnnotateItemPage;
