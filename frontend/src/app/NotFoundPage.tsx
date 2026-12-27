import { Link, useLocation } from 'react-router';

import { NoticePage } from '../components/layout/NoticePage';
import { buttonClass } from '../components/ui/buttonClass';

export function NotFoundPage() {
  const { pathname } = useLocation();
  return (
    <NoticePage
      title="This habitat does not exist."
      actions={
        <>
          <Link to="/world" className={buttonClass('primary', 'lg')}>
            Open the lab
          </Link>
          <Link to="/" className={buttonClass('secondary', 'lg')}>
            Return to the surface
          </Link>
        </>
      }
    >
      <p>
        GENESIS has no page at{' '}
        <span className="font-mono text-[0.9em] break-all text-mist-100">{pathname}</span>. The
        worlds are in the lab, and what was measured on them is on the home page.
      </p>
    </NoticePage>
  );
}
