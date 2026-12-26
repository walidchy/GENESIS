import { describe, expect, it } from 'vitest';

import engine from '../../../../backend/app/simulation/engine.py?raw';
import { PHASES } from './phases';

describe('the phases of a tick on the home page', () => {
  it('are the phases of the engine, in the order the engine runs them', () => {
    // The engine lists them in its own docstring: "4. **move** — turn, accelerate ..."
    const listed = [...engine.matchAll(/^(\d+)\. \*\*(\w+)\*\*/gm)];
    expect(listed.map((match) => Number(match[1]))).toEqual(PHASES.map((_, index) => index));
    expect(listed.map((match) => match[2])).toEqual(PHASES.map((phase) => phase.name));
  });

  it('says what every phase does', () => {
    for (const phase of PHASES) expect(phase.does.length).toBeGreaterThan(10);
  });
});
