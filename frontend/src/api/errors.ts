import { ApiError } from './client';

/** Translation key for a failure, so the UI shows a friendly message instead of a raw status. */
export const errorKey = (err: unknown): string => {
  if (err instanceof ApiError) {
    if (err.status === 0) return 'errors.network';
    if (err.status === 401) return 'errors.unauthorized';
    if (err.status === 403) return 'errors.forbidden';
    if (err.status === 404) return 'errors.notFound';
    if (err.status === 409) return 'errors.conflict';
    if (err.status === 413) return 'errors.tooLarge';
    if (err.status === 422 || err.status === 400) return 'errors.invalid';
    if (err.status === 429) return 'errors.rateLimited';
    if (err.status >= 500) return 'errors.server';
  }
  return 'errors.unknown';
};

/**
 * Friendly, translated text for a failure. For 400/409 the server's own detail is kept,
 * because it explains what to fix (e.g. "username already exists").
 */
export const describeError = (err: unknown, t: (key: string) => string): string => {
  if (err instanceof ApiError && (err.status === 400 || err.status === 409) && err.detail) return err.detail;
  return t(errorKey(err));
};
