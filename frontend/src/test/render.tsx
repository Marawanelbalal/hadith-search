import type { ReactElement, ReactNode } from 'react';
import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { LanguageProvider } from '../i18n/LanguageProvider';

/** Render inside the providers every page expects (router and language); rerender keeps them. */
export const renderWithProviders = (ui: ReactElement, path = '/') =>
  render(ui, {
    wrapper: ({ children }: { children: ReactNode }) => (
      <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <LanguageProvider>{children}</LanguageProvider>
      </MemoryRouter>
    ),
  });
