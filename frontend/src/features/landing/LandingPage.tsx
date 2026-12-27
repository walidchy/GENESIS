import { Link } from 'react-router';

import { LINKS } from '../../app/links';
import { SiteHeader } from '../../components/layout/SiteHeader';
import { buttonClass } from '../../components/ui/buttonClass';
import { GRAZER_COLOR } from '../world/chartColors';
import { type Finding, FINDINGS, shown } from './findings';
import { LiveWorld } from './LiveWorld';
import { PHASES } from './phases';

const H2 = 'font-display text-3xl leading-tight font-light text-mist-50 md:text-4xl';
const LEDE = 'mt-5 max-w-2xl text-base leading-relaxed text-mist-300 md:text-lg';
const SECTION = 'mx-auto max-w-6xl px-5 py-20 sm:px-6 md:py-28';

/** The means of one experiment as bars from zero, each scaled to the largest of its row. */
function Means({ finding }: { finding: Finding }) {
  const values = finding.figures.map((figure) => Number(figure.value.replaceAll(',', '')));
  const largest = Math.max(...values);
  return (
    <div>
      <dl className="grid grid-cols-[8.5rem_1fr_3.25rem] items-center gap-x-3 gap-y-2 text-sm">
        {finding.figures.map((figure, index) => (
          <div key={figure.condition} className="contents">
            <dt className="text-mist-300">{figure.condition}</dt>
            <dd aria-hidden className="h-2">
              <span
                className="block h-full rounded-r-sm"
                style={{
                  width: `${Math.max(1, ((values[index] ?? 0) / largest) * 100)}%`,
                  backgroundColor: GRAZER_COLOR,
                }}
              />
            </dd>
            <dd className="text-right text-mist-50 tabular-nums">{shown(figure.value)}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 text-sm leading-relaxed text-mist-400">{finding.measure}.</p>
    </div>
  );
}

export function LandingPage() {
  return (
    <>
      <SiteHeader />
      <main id="content">
        <LiveWorld
          actions={
            <>
              <Link to="/world" className={buttonClass('primary', 'lg')}>
                Open the lab
              </Link>
              <Link to="/experiments" className={buttonClass('secondary', 'lg')}>
                Design an experiment
              </Link>
            </>
          }
        >
          <h1
            id="hero-title"
            className="max-w-4xl font-display text-[clamp(2.25rem,5vw,4rem)] leading-[1.05] font-light text-mist-50"
          >
            A laboratory for artificial life.
            <br />
            Nothing in it is scripted.
          </h1>
        </LiveWorld>

        <section aria-labelledby="measured-title" className={SECTION}>
          <h2 id="measured-title" className={H2}>
            What has been measured
          </h2>
          <p className={LEDE}>
            Every experiment states its question and its prediction before it runs, then repeats
            each condition on independent seeds. Of twelve designs, three came out as predicted
            without reservation. The others failed, held in part or stayed open, and they are
            reported the same way.
          </p>
          <ul className="mt-12 border-t border-abyss-600/70">
            {FINDINGS.map((finding) => (
              <li
                key={finding.slug}
                className="grid gap-x-12 gap-y-5 border-b border-abyss-600/70 py-9 lg:grid-cols-12"
              >
                <h3 className="font-display text-xl leading-snug text-mist-50 lg:col-span-4">
                  {finding.question}
                </h3>
                <div className="lg:col-span-4">
                  <p className="leading-relaxed text-mist-200">{finding.found}</p>
                  <a
                    href={LINKS.note(finding.slug)}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-3 inline-block text-sm text-mist-200 underline decoration-abyss-400 underline-offset-4 transition-colors hover:text-mist-50 hover:decoration-mist-300"
                  >
                    Read the note<span className="sr-only">: {finding.question}</span>
                  </a>
                </div>
                <div className="lg:col-span-4">
                  <Means finding={finding} />
                </div>
              </li>
            ))}
          </ul>
          <p className="mt-5 text-sm text-mist-400">
            Bars start at zero and are scaled to the largest mean of their row.
          </p>
        </section>

        <section aria-labelledby="tick-title" className={`${SECTION} border-t border-abyss-600/60`}>
          <h2 id="tick-title" className={H2}>
            One tick of the world
          </h2>
          <p className={LEDE}>
            The engine takes every organism through the same fourteen phases, in this order, on
            every tick. The same settings and the same seed give the same world again, down to the
            last bit.
          </p>
          <ol className="mt-12 columns-1 gap-x-16 md:columns-2" start={0}>
            {PHASES.map((phase, index) => (
              <li
                key={phase.name}
                className="grid break-inside-avoid grid-cols-[2.25rem_1fr] border-t border-abyss-600/70 py-4"
              >
                <span aria-hidden className="pt-0.5 text-sm text-mist-400 tabular-nums">
                  {index}
                </span>
                <div>
                  <p className="font-medium text-mist-50">{phase.name}</p>
                  <p className="mt-1 text-sm leading-relaxed text-mist-300">{phase.does}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>

        <section
          aria-labelledby="not-title"
          className={`${SECTION} grid gap-x-12 gap-y-6 border-t border-abyss-600/60 lg:grid-cols-12`}
        >
          <h2 id="not-title" className={`${H2} lg:col-span-4`}>
            What GENESIS is not
          </h2>
          <p className="max-w-2xl text-base leading-relaxed text-mist-200 md:text-lg lg:col-span-8">
            GENESIS does not create life or conscious beings. Its organisms are simplified
            computational models inspired by living systems. They do not feel, understand or intend,
            and any claim about their behaviour has to be backed by a measurement from an experiment
            that anyone can run again.
          </p>
        </section>
      </main>

      <footer className="border-t border-abyss-600/60">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-8 gap-y-3 px-5 py-8 text-sm text-mist-400 sm:px-6">
          <p>
            Built by{' '}
            <a
              href={LINKS.author}
              target="_blank"
              rel="noreferrer"
              className="text-mist-200 transition-colors hover:text-mist-50"
            >
              Walid Chyboub
            </a>
            . MIT license. The engine runs on this machine and uses no cloud service.
          </p>
          <p className="flex gap-6">
            <a
              href={LINKS.docs}
              target="_blank"
              rel="noreferrer"
              className="transition-colors hover:text-mist-50"
            >
              Documentation
            </a>
            <a
              href={LINKS.repository}
              target="_blank"
              rel="noreferrer"
              className="transition-colors hover:text-mist-50"
            >
              Source on GitHub
            </a>
          </p>
        </div>
      </footer>
    </>
  );
}
