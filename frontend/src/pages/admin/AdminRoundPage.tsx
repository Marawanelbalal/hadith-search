import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { adminApi, type RoundDetail } from '../../api/research';
import { describeError } from '../../api/errors';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../../components/ErrorBanner';
import LoadingSpinner from '../../components/LoadingSpinner';
import RoundSettingsPanel from '../../components/admin/RoundSettingsPanel';
import AssignPanel from '../../components/admin/AssignPanel';
import ProgressPanel from '../../components/admin/ProgressPanel';
import AgreementPanel from '../../components/admin/AgreementPanel';

const AdminRoundPage = () => {
  const { roundId } = useParams();
  const id = Number(roundId);
  const { t } = useLanguage();
  const [round, setRound] = useState<RoundDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  const load = useCallback(() => {
    adminApi.round(id).then(setRound).catch((err) => setError(describeError(err, t)));
  }, [id, t]);
  useEffect(load, [load]);

  const run = (action: () => Promise<unknown>) => {
    setError(null);
    action().then(() => { load(); setVersion((v) => v + 1); }).catch((err) => setError(describeError(err, t)));
  };

  if (!round) return error ? <ErrorBanner message={error} /> : <div className="flex justify-center py-10"><LoadingSpinner /></div>;

  return (
    <div className="flex flex-col gap-6">
      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      <RoundSettingsPanel key={round.guidelines_version} round={round} run={run} />
      {round.status !== 'closed' && <AssignPanel round={round} onChanged={() => run(async () => undefined)} />}
      <ProgressPanel roundId={id} refreshKey={version} />
      <AgreementPanel roundId={id} refreshKey={version} />
    </div>
  );
};

export default AdminRoundPage;
