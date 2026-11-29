import { API_BASE_URL } from './config';

export const TOKEN_KEY = 'annotation_token';

/** An HTTP or network failure. `status` is 0 when the server could not be reached. */
export class ApiError extends Error {
  status: number;
  detail: string | null;
  constructor(message: string, status: number, detail: string | null = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

/** Fired on `window` when the server rejects the stored token; the auth provider signs out. */
export const SESSION_EXPIRED_EVENT = 'auth:session-expired';

export const isAbort =(err: unknown): boolean => err instanceof DOMException && err.name === 'AbortError';

export const readToken = (): string | null => {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
};

interface RequestOptions {
  method?: string;
  body?: unknown;
  signal?: AbortSignal;
  /** Send the stored sign-in token (default true). */
  auth?: boolean;
}

/** Parse a JSON body without throwing on HTML error pages from a proxy. */
const safeJson = async (response: Response): Promise<unknown> => {
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
};

const detailOf = (body: unknown): string | null => {
  if (body && typeof body === 'object' && 'detail' in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) return 'Some fields are invalid';
  }
  return null;
};

/** One request with JSON or form data in and JSON out; throws ApiError instead of returning sentinels. */
export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers = new Headers();
  let body: BodyInit | undefined;
  if (options.body instanceof FormData) {
    body = options.body;
  } else if (options.body !== undefined) {
    headers.set('Content-Type', 'application/json');
    body = JSON.stringify(options.body);
  }
  const token = options.auth === false ? null : readToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { method: options.method ?? 'GET', headers, body, signal: options.signal });
  } catch (err) {
    if (isAbort(err)) throw err;
    throw new ApiError('Network error', 0);
  }
  const data = await safeJson(response);
  if (!response.ok) {
    // Only a request that carried the token says anything about the session (not a failed sign-in).
    if (response.status === 401 && token) window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    const detail = detailOf(data);
    throw new ApiError(detail ?? `Request failed (${response.status})`, response.status, detail);
  }
  return data as T;
}
