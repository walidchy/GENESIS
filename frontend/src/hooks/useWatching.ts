import { useEffect, useState } from 'react';

/**
 * Whether an element can be seen right now: it is on screen and its tab is in front. A live
 * picture is only worth what it costs while somebody can look at it.
 */
export function useWatching(ref: React.RefObject<Element | null>): boolean {
  const [onScreen, setOnScreen] = useState(true);
  const [inFront, setInFront] = useState(() => !document.hidden);

  useEffect(() => {
    const element = ref.current;
    if (!element || typeof IntersectionObserver === 'undefined') return;
    const observer = new IntersectionObserver(([entry]) => {
      if (entry) setOnScreen(entry.isIntersecting);
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [ref]);

  useEffect(() => {
    const update = () => setInFront(!document.hidden);
    document.addEventListener('visibilitychange', update);
    return () => document.removeEventListener('visibilitychange', update);
  }, []);

  return onScreen && inFront;
}
