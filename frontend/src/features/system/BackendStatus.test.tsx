import { render, screen } from '@testing-library/react';

import { BackendStatus } from './BackendStatus';

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('BackendStatus', () => {
  it('shows online with the engine version when health is ok', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        text: () =>
          Promise.resolve(
            JSON.stringify({
              status: 'ok',
              service: 'genesis',
              version: '0.1.0',
              engine_version: '0.1.0',
              environment: 'test',
              database: 'ok',
              database_backend: 'sqlite',
              python: '3.13',
              numpy: '2.5',
              time: '',
            }),
          ),
      }),
    );
    render(<BackendStatus />);
    expect(await screen.findByText('engine online')).toBeInTheDocument();
    expect(screen.getByText('v0.1.0')).toBeInTheDocument();
  });

  it('shows offline when the backend cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
    render(<BackendStatus />);
    expect(await screen.findByText('engine offline')).toBeInTheDocument();
  });
});
