import { Link } from 'react-router-dom';
import { useLanguage } from '../i18n/useLanguage';
import Panel from '../components/Panel';

const POINTS = ['guidelines.meaning', 'guidelines.arabic', 'guidelines.authenticity', 'guidelines.consistency',
  'guidelines.unsure'];

/** General guidelines for every round; each round can add its own on its onboarding page. */
const AnnotationGuidelinesPage = () => {
  const { t } = useLanguage();
  return (
    <main className="flex-grow w-full max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-10 lg:py-12 flex flex-col gap-6 page-enter">
      <div className="flex flex-col gap-2">
        <h1 className="font-display-lg text-display-lg text-primary dark:text-dark-primary">{t('onboarding.general')}</h1>
        <p className="text-on-surface-variant dark:text-dark-on-surface-variant">{t('guidelines.task')}</p>
      </div>
      <Panel title={t('onboarding.scale')}>
        <ul className="flex flex-col gap-2">
          {['onboarding.grade2', 'onboarding.grade1', 'onboarding.grade0', 'onboarding.unresolved', 'onboarding.skip']
            .map((key) => <li key={key}>{t(key)}</li>)}
        </ul>
        <p>{t('onboarding.rubricNote')}</p>
        <p>{t('onboarding.evidence')}</p>
      </Panel>
      <Panel title={t('guidelines.title')}>
        <ul className="list-disc ps-6 flex flex-col gap-2">
          {POINTS.map((key) => <li key={key}>{t(key)}</li>)}
        </ul>
        <p className="text-sm text-on-surface-variant dark:text-dark-on-surface-variant">{t('onboarding.keys')}</p>
      </Panel>
      <Link to="/dev/annotate" className="self-center px-6 py-3 bg-primary dark:bg-dark-primary text-on-primary dark:text-dark-on-primary rounded-lg font-medium">
        {t('annotate.title')}
      </Link>
    </main>
  );
};

export default AnnotationGuidelinesPage;
