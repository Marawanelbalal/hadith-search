import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, request, TOKEN_KEY } from './client';
import { describeError, errorKey } from './errors';

const respond = (status: number, body: string) =>
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(body, { status }));

afterEach(() => vi.restoreAllMocks());

describe('request', () => {
  it('returns parsed JSON and sends the stored token', async () => {
    localStorage.setItem(TOKEN_KEY, 'tok');
    const fetchMock = respond(200, '{"ok":true}');
    await expect(request<{ ok: boolean }>('/x')).resolves.toEqual({ ok: true });
    const headers = fetchMock.mock.calls[0][1]?.headers as Headers;
    expect(headers.get('Authorization')).toBe('Bearer tok');
  });

  it('throws ApiError with the server detail', async () => {
    respond(400, '{"detail":"username already exists"}');
    const err = await request('/x').catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(400);
    expect((err as ApiError).detail).toBe('username already exists');
  });

  it('survives an HTML error page from a proxy', async () => {
    respond(502, '<html>Bad gateway</html>');
    const err = (await request('/x').catch((e: unknown) => e)) as ApiError;
    expect(err.status).toBe(502);
    expect(err.detail).toBeNull();
  });

  it('reports network failures as status 0', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'));
    const err = (await request('/x').catch((e: unknown) => e)) as ApiError;
    expect(err.status).toBe(0);
  });

  it('sends JSON bodies', async () => {
    const fetchMock = respond(200, '{}');
    await request('/x', { method: 'POST', body: { a: 1 } });
    expect(fetchMock.mock.calls[0][1]?.body).toBe('{"a":1}');
  });
});

describe('error messages', () => {
  const t = (key: string) => `t:${key}`;

  it('maps statuses to translation keys', () => {
    expect(errorKey(new ApiError('', 0))).toBe('errors.network');
    expect(errorKey(new ApiError('', 429))).toBe('errors.rateLimited');
    expect(errorKey(new ApiError('', 503))).toBe('errors.server');
    expect(errorKey(new Error('x'))).toBe('errors.unknown');
  });

  it('keeps the server detail for validation errors only', () => {
    expect(describeError(new ApiError('', 400, 'fix this'), t)).toBe('fix this');
    expect(describeError(new ApiError('', 500, 'traceback'), t)).toBe('t:errors.server');
  });
});
