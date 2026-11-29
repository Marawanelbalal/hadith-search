import { useEffect, useState } from 'react';
import { request } from '../api/client';

export type ServerMode = 'annotation' | 'search' | 'research' | null;

let cached: Promise<ServerMode> | null = null;

const fetchMode = (): Promise<ServerMode> => {
  cached ??= request<{ mode: ServerMode }>('/healthz', { auth: false })
    .then((data) => data.mode)
    .catch(() => {
      cached = null;  // try again next time; null means "unknown", so nothing is hidden
      return null;
    });
  return cached;
};

/**
 * The backend's APP_MODE: `undefined` while loading, `null` if it could not be read.
 * The annotation deployment has no search endpoints, so search UI is hidden there.
 */
export const useServerMode = (): ServerMode | undefined => {
  const [mode, setMode] = useState<ServerMode | undefined>(undefined);
  useEffect(() => {
    let active = true;
    fetchMode().then((value) => { if (active) setMode(value); });
    return () => { active = false; };
  }, []);
  return mode;
};
