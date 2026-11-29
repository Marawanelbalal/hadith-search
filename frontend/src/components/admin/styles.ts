// Shared class names for admin forms and tables, so every admin page looks the same.
export const input = 'px-3 py-2 rounded-lg border border-outline dark:border-dark-outline bg-surface dark:bg-dark-surface text-on-surface dark:text-dark-on-surface';
export const primaryButton = 'px-4 py-2 rounded-lg bg-primary dark:bg-dark-primary text-on-primary dark:text-dark-on-primary font-semibold disabled:opacity-40';
export const secondaryButton = 'px-4 py-2 rounded-lg border border-outline-variant dark:border-dark-outline-variant hover:bg-surface-container dark:hover:bg-dark-surface-container disabled:opacity-40';
export const table = 'w-full text-sm border-collapse';
export const th = 'text-start font-semibold px-3 py-2 border-b border-outline-variant dark:border-dark-outline-variant';
export const td = 'px-3 py-2 border-b border-outline-variant/50 dark:border-dark-outline-variant/50 align-top';

export const formatNumber = (value: number | null | undefined, digits = 3): string =>
  value === null || value === undefined ? '—' : Number.isInteger(value) ? String(value) : value.toFixed(digits);
