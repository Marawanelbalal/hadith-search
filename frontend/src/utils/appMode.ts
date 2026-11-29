// The user/dev mode only decides which home page "/" opens and which nav links show.
// Access control is enforced by the backend and by role-based route guards, not by this flag.
export type AppMode = 'user' | 'dev';

export const APP_MODE_KEY = 'app_mode';

export const getAppMode = (): AppMode => {
  try {
    return localStorage.getItem(APP_MODE_KEY) === 'dev' ? 'dev' : 'user';
  } catch {
    return 'user';
  }
};

export const setAppMode = (mode: AppMode): void => {
  try {
    localStorage.setItem(APP_MODE_KEY, mode);
  } catch {
    // storage unavailable (private window): the mode simply is not remembered
  }
};
