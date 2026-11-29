import { useCallback, useEffect, useRef } from 'react';

/**
 * Milliseconds the page was visible since the last `take()`. Time with the tab hidden is not
 * counted, so the per-item time reflects actual work.
 */
export const useActiveTime = (resetKey: unknown) => {
  const accumulated = useRef(0);
  const since = useRef<number | null>(null);

  useEffect(() => {
    accumulated.current = 0;
    since.current = document.visibilityState === 'visible' ? performance.now() : null;
    const onVisibility = () => {
      if (document.visibilityState === 'visible') {
        since.current = performance.now();
      } else if (since.current !== null) {
        accumulated.current += performance.now() - since.current;
        since.current = null;
      }
    };
    document.addEventListener('visibilitychange', onVisibility);
    return () => document.removeEventListener('visibilitychange', onVisibility);
  }, [resetKey]);

  return useCallback(() => {
    const now = performance.now();
    const total = accumulated.current + (since.current !== null ? now - since.current : 0);
    accumulated.current = 0;
    since.current = document.visibilityState === 'visible' ? now : null;
    return Math.round(total);
  }, []);
};
