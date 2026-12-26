import { describe, expect, it } from 'vitest';

import { FINDINGS, shown } from './findings';

/** The research notes of the repository, as text, by file name. */
const NOTES = Object.fromEntries(
  Object.entries(
    import.meta.glob<string>('../../../../docs/research/*.md', {
      query: '?raw',
      import: 'default',
      eager: true,
    }),
  ).map(([path, text]) => [path.split('/').pop() ?? path, text.replaceAll('**', '')]),
);

describe('the findings on the home page', () => {
  it('finds the notes it is checked against', () => {
    expect(Object.keys(NOTES)).toContain('README.md');
    for (const { slug } of FINDINGS) expect(Object.keys(NOTES)).toContain(`${slug}.md`);
  });

  it('asks and answers in the words of the research index', () => {
    const rows = (NOTES['README.md'] ?? '').split('\n');
    for (const finding of FINDINGS) {
      const row = rows.find((line) => line.includes(`(${finding.slug}.md)`));
      expect(row, finding.slug).toBeDefined();
      expect(row).toContain(`| ${finding.question} |`);
      expect(row).toContain(`| ${finding.found} |`);
    }
  });

  it('shows no figure that its note does not print', () => {
    for (const finding of FINDINGS) {
      const note = NOTES[`${finding.slug}.md`] ?? '';
      for (const figure of finding.figures) {
        expect(note, `${finding.slug}: ${figure.value}`).toContain(`| ${figure.value} |`);
      }
    }
  });

  it('counts the designs as the research index does', () => {
    // The page says: of twelve designs, three came out as predicted without reservation.
    expect(NOTES['README.md']).toContain(
      'Of the twelve designs behind these notes, three came out as predicted without reservation.',
    );
  });

  it('rounds for display without changing what is said', () => {
    expect(shown('327.3')).toBe('327');
    expect(shown('1122')).toBe('1,122');
    expect(shown('3,489')).toBe('3,489');
    expect(shown('267.0')).toBe('267');
    expect(shown('19.6')).toBe('20');
    expect(shown('0.511')).toBe('0.51');
  });
});
