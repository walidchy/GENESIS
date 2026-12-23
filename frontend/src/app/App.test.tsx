import { render, screen } from '@testing-library/react';

import { App } from './App';

describe('App', () => {
  it('renders the GENESIS wordmark and mark', () => {
    render(<App />);
    expect(screen.getByRole('heading', { name: 'GENESIS' })).toBeInTheDocument();
    expect(screen.getByRole('img', { name: 'GENESIS' })).toBeInTheDocument();
  });
});
