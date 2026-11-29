import { describe, expect, it, vi } from 'vitest';
import { fireEvent, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import SearchBar from './SearchBar';
import { renderWithProviders } from '../test/render';

describe('SearchBar', () => {
  it('submits the text shown in the box with Enter', async () => {
    const onSearch = vi.fn();
    renderWithProviders(<SearchBar onSearch={onSearch} />);
    const box = screen.getByRole('searchbox');
    await userEvent.type(box, 'first');
    await userEvent.clear(box);
    await userEvent.type(box, 'second{Enter}');
    expect(onSearch).toHaveBeenCalledTimes(1);
    expect(onSearch).toHaveBeenCalledWith('second', 'en');
  });

  it('uses the committed input value even if state lags (IME / browser autocomplete)', () => {
    const onSearch = vi.fn();
    renderWithProviders(<SearchBar onSearch={onSearch} />);
    const box = screen.getByRole('searchbox') as HTMLInputElement;
    // Simulate the browser writing the value without React seeing an input event first.
    box.value = 'الصلاة';
    fireEvent.submit(box.closest('form')!);
    expect(onSearch).toHaveBeenCalledWith('الصلاة', 'ar');
  });

  it('ignores empty submissions', () => {
    const onSearch = vi.fn();
    renderWithProviders(<SearchBar onSearch={onSearch} />);
    fireEvent.submit(screen.getByRole('search'));
    expect(onSearch).not.toHaveBeenCalled();
  });

  it('follows a new initial query from the page', () => {
    const { rerender } = renderWithProviders(<SearchBar onSearch={vi.fn()} initialQuery="one" />);
    expect((screen.getByRole('searchbox') as HTMLInputElement).value).toBe('one');
    rerender(<SearchBar onSearch={vi.fn()} initialQuery="two" />);
    expect((screen.getByRole('searchbox') as HTMLInputElement).value).toBe('two');
  });
});
