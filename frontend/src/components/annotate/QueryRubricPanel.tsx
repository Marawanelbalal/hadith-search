import Panel from '../Panel';
import { useLanguage } from '../../i18n/useLanguage';
import type { AnnotationItem } from '../../api/research';

const QueryRubricPanel = ({ item }: { item: AnnotationItem }) => {
  const { t } = useLanguage();
  return (
    <Panel title={t('item.query')}>
      <p dir="rtl" lang="ar" className="font-body-arabic text-2xl leading-relaxed text-on-surface dark:text-dark-on-surface">
        {item.query?.text_ar}
      </p>
      {item.query?.text_en && (
        <p dir="ltr" lang="en" className="text-on-surface-variant dark:text-dark-on-surface-variant">{item.query.text_en}</p>
      )}
      {item.rubric && (
        <div className="flex flex-col gap-2">
          <h3 className="font-ui-label font-semibold text-on-surface dark:text-dark-on-surface">{t('item.rubric')}</h3>
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-2">
            {(['2', '1', '0'] as const).map((grade) => (
              <div key={grade} className="contents">
                <dt className="font-ui-label font-bold text-primary dark:text-dark-primary">{grade}</dt>
                <dd dir="auto" className="text-on-surface dark:text-dark-on-surface">{item.rubric![grade]}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
    </Panel>
  );
};

export default QueryRubricPanel;
