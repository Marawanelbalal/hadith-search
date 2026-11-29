import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { adminApi, type User } from '../../api/research';
import { describeError } from '../../api/errors';
import { useAuth } from '../../api/auth';
import { useLanguage } from '../../i18n/useLanguage';
import ErrorBanner from '../../components/ErrorBanner';
import Panel from '../../components/Panel';
import { input, primaryButton, secondaryButton, table, td, th } from '../../components/admin/styles';

const AdminUsersPage = () => {
  const { t } = useLanguage();
  const { annotator: me } = useAuth();
  const [users, setUsers] = useState<User[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [form, setForm] = useState({ username: '', password: '', role: 'annotator' });
  const [passwords, setPasswords] = useState<Record<number, string>>({});

  const load = useCallback(() => {
    adminApi.users().then((d) => setUsers(d.users)).catch((err) => setError(describeError(err, t)));
  }, [t]);
  useEffect(load, [load]);

  const run = async (action: () => Promise<unknown>, success?: string) => {
    setError(null);
    setNotice(null);
    try {
      await action();
      if (success) setNotice(success);
      load();
    } catch (err) {
      setError(describeError(err, t));
    }
  };

  const create = (e: FormEvent) => {
    e.preventDefault();
    run(async () => {
      await adminApi.addUser(form);
      setForm({ username: '', password: '', role: 'annotator' });
    }, t('admin.users.created'));
  };

  return (
    <div className="flex flex-col gap-6">
      <ErrorBanner message={error} onDismiss={() => setError(null)} />
      {notice && <p role="status" className="p-3 rounded-lg bg-surface-container dark:bg-dark-surface-container">{notice}</p>}
      <Panel title={t('admin.users.create')}>
        <form onSubmit={create} className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1">
            <span>{t('admin.users.username')}</span>
            <input className={input} value={form.username} required minLength={3} maxLength={64} pattern="[A-Za-z0-9_.\-]+"
              onChange={(e) => setForm({ ...form, username: e.target.value })} autoComplete="off" />
          </label>
          <label className="flex flex-col gap-1">
            <span>{t('admin.users.password')}</span>
            <input className={input} type="password" value={form.password} required minLength={10} maxLength={256}
              onChange={(e) => setForm({ ...form, password: e.target.value })} autoComplete="new-password" />
          </label>
          <label className="flex flex-col gap-1">
            <span>{t('admin.users.role')}</span>
            <select className={input} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
              <option value="annotator">{t('admin.users.role.annotator')}</option>
              <option value="admin">{t('admin.users.role.admin')}</option>
            </select>
          </label>
          <button type="submit" className={primaryButton}>{t('admin.users.create')}</button>
        </form>
      </Panel>
      <Panel title={t('admin.users')}>
        <div className="overflow-x-auto">
          <table className={table}>
            <thead><tr>
              <th className={th}>{t('admin.users.pseudonym')}</th><th className={th}>{t('admin.users.username')}</th>
              <th className={th}>{t('admin.users.role')}</th><th className={th}>{t('admin.users.active')}</th>
              <th className={th}>{t('admin.users.lastLogin')}</th><th className={th}>{t('admin.users.resetPassword')}</th>
            </tr></thead>
            <tbody>
              {users.map((user) => {
                const self = user.id === me?.id;
                return (
                  <tr key={user.id}>
                    <td className={`${td} font-mono`}>{user.pseudonym}</td>
                    <td className={td}>{user.username}</td>
                    <td className={td}>
                      <select className={input} value={user.role} disabled={self} aria-label={t('admin.users.role')}
                        onChange={(e) => run(() => adminApi.changeUser(user.id, { role: e.target.value }))}>
                        <option value="annotator">{t('admin.users.role.annotator')}</option>
                        <option value="admin">{t('admin.users.role.admin')}</option>
                      </select>
                    </td>
                    <td className={td}>
                      <button type="button" className={secondaryButton} disabled={self}
                        onClick={() => run(() => adminApi.changeUser(user.id, { is_active: !user.is_active }))}>
                        {user.is_active ? t('admin.users.deactivate') : t('admin.users.activate')}
                      </button>
                    </td>
                    <td className={td}>{user.last_login_at ? new Date(user.last_login_at).toLocaleString() : t('admin.users.never')}</td>
                    <td className={td}>
                      <div className="flex gap-2">
                        <input className={`${input} w-40`} type="password" minLength={10} autoComplete="new-password"
                          aria-label={t('admin.users.resetPassword')} value={passwords[user.id] ?? ''}
                          onChange={(e) => setPasswords({ ...passwords, [user.id]: e.target.value })} />
                        <button type="button" className={secondaryButton} disabled={(passwords[user.id] ?? '').length < 10}
                          onClick={() => run(async () => {
                            await adminApi.changeUser(user.id, { password: passwords[user.id] });
                            setPasswords({ ...passwords, [user.id]: '' });
                          }, t('admin.users.passwordChanged'))}>
                          {t('common.save')}
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
};

export default AdminUsersPage;
