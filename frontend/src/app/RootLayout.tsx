import { Outlet } from 'react-router';

/** Top-level layout. Pages own their chrome: the landing page and the full-screen lab differ. */
export function RootLayout() {
  return (
    <div className="min-h-full bg-abyss-900 text-mist-100">
      <Outlet />
    </div>
  );
}
