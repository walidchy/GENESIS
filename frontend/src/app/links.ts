/** External links used across the interface. */
export const LINKS = {
  repository: 'https://github.com/walidchy/GENESIS',
  docs: 'https://github.com/walidchy/GENESIS/tree/main/docs',
  author: 'https://walidchyboub.com',
  /** A research note: docs/research/<slug>.md, as GitHub shows it. */
  note: (slug: string) => `https://github.com/walidchy/GENESIS/blob/main/docs/research/${slug}.md`,
} as const;
