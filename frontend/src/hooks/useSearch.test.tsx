import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, renderHook, waitFor } from '@testing-library/react';
import { useSearch } from './useSearch';

const result = (id: number) => ({
  hadith: { hadith_id: id, book: 'b', hadith_en_text: '', hadith_ar_text: '', chapter_title_ar: '', chapter_title_en: '',
    grade: 'Sahih', raw_grade: '', reference: '', in_book_reference: '' },
  score: 1,
});

/** fetch mock whose responses resolve only when the test says so, in any order. */
const deferredFetch = () => {
  const pending: { resolve: (r: Response) => void; signal?: AbortSignal | null }[] = [];
  vi.spyOn(globalThis, 'fetch').mockImplementation((_url, init) => new Promise((resolve, reject) => {
    init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
    pending.push({ resolve, signal: init?.signal });
  }));
  const respond = (index: number, ids: number[]) => pending[index].resolve(
    new Response(JSON.stringify({ number_of_results: ids.length, results: ids.map(result) }), { status: 200 }));
  return { pending, respond };
};

afterEach(() => vi.restoreAllMocks());

describe('useSearch', () => {
  it('ignores a slow older response that arrives after a newer one', async () => {
    const { respond } = deferredFetch();
    const { result: hook } = renderHook(() => useSearch());
    act(() => { hook.current.run('bm25', { query: 'old', lang: 'en' }); });
    act(() => { hook.current.run('bm25', { query: 'new', lang: 'en' }); });
    await act(async () => { respond(1, [2]); });
    await waitFor(() => expect(hook.current.loading).toBe(false));
    await act(async () => { respond(0, [1]); });  // the stale one, too late
    expect(hook.current.results.map((r) => r.hadith.hadith_id)).toEqual([2]);
  });

  it('aborts the previous request when a new search starts', () => {
    const { pending } = deferredFetch();
    const { result: hook } = renderHook(() => useSearch());
    act(() => { hook.current.run('bm25', { query: 'a', lang: 'en' }); });
    act(() => { hook.current.run('bm25', { query: 'b', lang: 'en' }); });
    expect(pending[0].signal?.aborted).toBe(true);
    expect(pending[1].signal?.aborted).toBe(false);
  });

  it('reports failures as a translation key and clears results', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{}', { status: 503 }));
    const { result: hook } = renderHook(() => useSearch());
    await act(async () => { await hook.current.run('bm25', { query: 'x', lang: 'en' }); });
    expect(hook.current.error).toBe('errors.server');
    expect(hook.current.results).toEqual([]);
  });

  it('aborts the request in flight when the page unmounts', () => {
    const { pending } = deferredFetch();
    const { result: hook, unmount } = renderHook(() => useSearch());
    act(() => { hook.current.run('bm25', { query: 'a', lang: 'en' }); });
    unmount();
    expect(pending[0].signal?.aborted).toBe(true);
  });
});
