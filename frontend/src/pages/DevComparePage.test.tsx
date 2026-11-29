import { afterEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import DevComparePage from './DevComparePage';
import { renderWithProviders } from '../test/render';

const hadith = (id: number) => ({
  hadith: { hadith_id: id, book: 'Sahih al-Bukhari', hadith_en_text: `text ${id}`, hadith_ar_text: '', chapter_title_ar: '',
    chapter_title_en: `chapter ${id}`, grade: 'Sahih', raw_grade: 'Sahih', reference: `ref ${id}`, in_book_reference: '' },
  score: 1,
});

afterEach(() => vi.restoreAllMocks());

describe('DevComparePage', () => {
  it('fills both columns from their own algorithm, even when B answers first', async () => {
    const resolvers: Record<string, (r: Response) => void> = {};
    vi.spyOn(globalThis, 'fetch').mockImplementation((url) => new Promise((resolve) => {
      resolvers[String(url).split('/search/')[1]] = resolve;
    }));
    renderWithProviders(<DevComparePage />);
    await userEvent.type(screen.getByRole('searchbox'), 'prayer{Enter}');
    await waitFor(() => expect(Object.keys(resolvers).sort()).toEqual(['bm25', 'bm25-prf']));
    const reply = (ids: number[]) => new Response(JSON.stringify({ number_of_results: ids.length, results: ids.map(hadith) }));
    resolvers['bm25'](reply([20]));        // column B first
    resolvers['bm25-prf'](reply([10]));    // then column A
    expect(await screen.findByText('text 10')).toBeTruthy();
    expect(await screen.findByText('text 20')).toBeTruthy();
  });
});
