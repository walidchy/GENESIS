import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { cx } from '../../lib/cx';
import { Badge } from './Badge';
import { Button } from './Button';
import { Panel, Stat } from './Panel';

describe('UI primitives', () => {
  it('joins class names and skips falsy parts', () => {
    expect(cx('a', false, null, undefined, 'b')).toBe('a b');
  });

  it('Button defaults to type=button and handles clicks', async () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Run</Button>);
    const button = screen.getByRole('button', { name: 'Run' });
    expect(button).toHaveAttribute('type', 'button');
    await userEvent.click(button);
    expect(onClick).toHaveBeenCalledOnce();
  });

  it('disabled Button does not fire', async () => {
    const onClick = vi.fn();
    render(
      <Button disabled onClick={onClick}>
        Run
      </Button>,
    );
    await userEvent.click(screen.getByRole('button', { name: 'Run' }));
    expect(onClick).not.toHaveBeenCalled();
  });

  it('Panel renders title and body', () => {
    render(
      <Panel title="Inspector" eyebrow="organism">
        body
      </Panel>,
    );
    expect(screen.getByRole('heading', { name: 'Inspector' })).toBeInTheDocument();
    expect(screen.getByText('body')).toBeInTheDocument();
  });

  it('Stat shows value and unit', () => {
    render(<Stat label="Energy" value="42.0" unit="EU" />);
    expect(screen.getByText('42.0')).toBeInTheDocument();
    expect(screen.getByText('EU')).toBeInTheDocument();
  });

  it('Badge renders children', () => {
    render(<Badge tone="moss">alive</Badge>);
    expect(screen.getByText('alive')).toBeInTheDocument();
  });
});
