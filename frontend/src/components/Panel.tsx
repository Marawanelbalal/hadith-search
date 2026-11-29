import type { ReactNode } from 'react';

interface PanelProps {
  title?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}

/** The bordered card used across the annotation and admin pages. */
const Panel = ({ title, actions, children, className = '' }: PanelProps) => (
  <section className={`flex flex-col gap-4 p-5 bg-surface-container-lowest dark:bg-dark-surface-container-lowest border border-outline-variant dark:border-dark-outline-variant rounded-xl ${className}`}>
    {(title || actions) && (
      <div className="flex flex-wrap items-center justify-between gap-3">
        {title && <h2 className="font-ui-label text-lg font-semibold text-primary dark:text-dark-primary">{title}</h2>}
        {actions}
      </div>
    )}
    {children}
  </section>
);

export default Panel;
