import { describe, expect, it } from 'vitest';
import en from './translations/en';
import ar from './translations/ar';

describe('translations', () => {
  it('English and Arabic define exactly the same keys', () => {
    const missingInArabic = Object.keys(en).filter((key) => !(key in ar));
    const missingInEnglish = Object.keys(ar).filter((key) => !(key in en));
    expect(missingInArabic).toEqual([]);
    expect(missingInEnglish).toEqual([]);
  });

  it('never uses a placeholder in Arabic that the English text does not provide', () => {
    // Arabic may leave out English-only helpers such as the plural "{s}".
    const placeholders = (text: string) => new Set(text.match(/\{\w+\}/g) ?? []);
    const unknown = Object.keys(ar).filter((key) => key in en
      && [...placeholders(ar[key])].some((p) => !placeholders(en[key]).has(p)));
    expect(unknown).toEqual([]);
  });
});
