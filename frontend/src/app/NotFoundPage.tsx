import { Link } from 'react-router';

import { GenesisMark } from '../components/brand/GenesisMark';

export function NotFoundPage() {
  return (
    <main className="grid min-h-screen place-items-center px-6 text-center">
      <div className="flex flex-col items-center gap-4">
        <GenesisMark size={64} />
        <p className="eyebrow">404 · no organism found here</p>
        <h1 className="font-display text-3xl text-mist-50">This habitat does not exist.</h1>
        <Link to="/" className="text-sm text-lumen-300 underline-offset-4 hover:underline">
          Return to the surface
        </Link>
      </div>
    </main>
  );
}
