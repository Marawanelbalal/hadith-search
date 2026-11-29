import { useId, type ReactNode } from 'react';

const input = 'px-4 py-3 bg-surface dark:bg-dark-surface border border-outline dark:border-dark-outline rounded-lg'
  + ' text-on-surface dark:text-dark-on-surface focus:outline-none focus:border-primary dark:focus:border-dark-primary'
  + ' transition-colors';

interface AuthFieldProps {
  label: string;
  type: 'text' | 'password';
  value: string;
  onChange: (value: string) => void;
  autoComplete: string;
  hint?: string;
}

/** A labelled sign-in/sign-up input; the label is tied to the field so clicking it focuses the input. */
export const AuthField = ({ label, type, value, onChange, autoComplete, hint }: AuthFieldProps) => {
  const id = useId();
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="font-label-lg text-on-surface dark:text-dark-on-surface">{label}</label>
      <input id={id} type={type} value={value} onChange={(e) => onChange(e.target.value)} autoComplete={autoComplete}
             placeholder={hint} dir="auto" required className={input} />
    </div>
  );
};

export const AuthSubmit = ({ busy, children }: { busy: boolean; children: ReactNode }) => (
  <button
    type="submit"
    disabled={busy}
    className="px-4 py-3 bg-primary dark:bg-dark-primary text-on-primary dark:text-dark-on-primary rounded-lg font-medium hover:opacity-90 transition-opacity disabled:opacity-50 disabled:cursor-not-allowed"
  >
    {children}
  </button>
);
