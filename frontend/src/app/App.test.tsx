import { render, screen } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';

import { routes } from './router';

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  return render(<RouterProvider router={router} />);
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline in tests')));
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('routing', () => {
  it('renders the landing page at /', async () => {
    renderAt('/');
    expect(
      screen.getByRole('heading', { level: 1, name: /living laboratory for digital organisms/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'What GENESIS is not' })).toBeInTheDocument();
    expect(await screen.findByText('engine offline')).toBeInTheDocument();
  });

  it('renders the not-found page for unknown paths', () => {
    renderAt('/nowhere');
    expect(
      screen.getByRole('heading', { name: 'This habitat does not exist.' }),
    ).toBeInTheDocument();
  });
});
