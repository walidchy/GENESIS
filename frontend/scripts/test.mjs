/**
 * Start Vitest from this folder as Windows itself spells it.
 *
 * Windows accepts a drive letter in either case, and some terminals (cmd and Git Bash inside
 * VS Code) hand a program the folder as `c:\...`. Vitest then loads its own modules twice, once
 * under each spelling, and every test file fails with "Vitest failed to find the current
 * suite". Asking the file system for the folder's real name and starting Vitest from there
 * gives one spelling everywhere. On other systems this changes nothing.
 *
 * Usage: node scripts/test.mjs run [files...]   (what `npm run test` does)
 */
import { spawnSync } from 'node:child_process';
import { realpathSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = realpathSync.native(join(dirname(fileURLToPath(import.meta.url)), '..'));
const vitest = join(root, 'node_modules', 'vitest', 'vitest.mjs');
const done = spawnSync(process.execPath, [vitest, ...process.argv.slice(2)], {
  cwd: root,
  stdio: 'inherit',
});
process.exit(done.status ?? 1);
