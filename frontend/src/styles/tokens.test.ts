import { readFileSync } from 'node:fs';

import { describe, expect, it } from 'vitest';

import * as tokens from './tokens';

// Read from the disk, because the test run leaves every imported stylesheet empty. Reading a
// file is what Node does, so this one test is type-checked with the tools' configuration.
const stylesheet = readFileSync('src/styles/index.css', 'utf8');

describe('the colours kept for code that paints by itself', () => {
  it.each(Object.entries(tokens))('%s is the colour the stylesheet gives it', (name, colour) => {
    const variable = `--color-${name.toLowerCase().replace('_', '-')}`;
    const declared = new RegExp(`${variable}:\\s*(#[0-9a-f]{6});`).exec(stylesheet)?.[1];
    expect(declared).toBe(colour);
  });
});
