import { useState, useRef, useCallback, useMemo, type ReactNode } from 'react';
import { getHadithById } from './services';
import { isAbort } from './client';
import { errorKey } from './errors';
import { ApiContext, type ApiContextValue, type ApiState } from './apiContext';

export const ApiProvider = ({ children }: { children: ReactNode }) => {
  const [loading, setLoading] = useState<ApiState['loading']>({ hadith: false });
  const [errors, setErrors] = useState<ApiState['errors']>({ hadith: null });
  const hadithControllerRef = useRef<AbortController | null>(null);

  const clearError = useCallback((operation: keyof ApiState['errors']) => {
    setErrors((prev) => ({ ...prev, [operation]: null }));
  }, []);

  const cancelHadith = useCallback(() => {
    hadithControllerRef.current?.abort();
    hadithControllerRef.current = null;
    setLoading({ hadith: false });
  }, []);

  const getHadith = useCallback(async (id: number | 'random') => {
    hadithControllerRef.current?.abort();
    const controller = new AbortController();
    hadithControllerRef.current = controller;
    setLoading({ hadith: true });
    setErrors({ hadith: null });
    try {
      return await getHadithById(id, controller.signal);
    } catch (err) {
      if (!isAbort(err) && hadithControllerRef.current === controller) setErrors({ hadith: errorKey(err) });
      return null;
    } finally {
      // Only the latest request may clear the loading flag.
      if (hadithControllerRef.current === controller) setLoading({ hadith: false });
    }
  }, []);

  const value = useMemo<ApiContextValue>(() => ({ loading, errors, getHadith, cancelHadith, clearError }),
    [loading, errors, getHadith, cancelHadith, clearError]);

  return <ApiContext.Provider value={value}>{children}</ApiContext.Provider>;
};
