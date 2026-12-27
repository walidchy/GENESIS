import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

afterEach(() => {
  cleanup();
});

// jsdom has no canvas: it answers null to getContext and prints a notice every time. The
// answer is kept and the notice is not, so a failing test is not buried under hundreds of them.
HTMLCanvasElement.prototype.getContext = (() => null) as HTMLCanvasElement['getContext'];
