import type { ReactNode } from 'react';

import { Link } from 'react-router';

import { LINKS } from '../../app/links';
import { GenesisMark, GenesisWordmark } from '../../components/brand/GenesisMark';
import { BackendStatus } from '../system/BackendStatus';

const PILLARS: Array<{ eyebrow: string; title: string; body: string; accent: string }> = [
  {
    eyebrow: '01 · ecosystem',
    title: 'A world with constraints',
    body: 'Biomes, seasons, day and night, obstacles and food that regrows. Energy is finite: every movement, sense and offspring has a cost, and no trait is free.',
    accent: 'text-lumen-300',
  },
  {
    eyebrow: '02 · genome',
    title: 'Heredity and variation',
    body: 'Bounded genes shape body, senses and life history. Offspring inherit them with mutation; lineages persist, diverge into simulated species or go extinct.',
    accent: 'text-moss-300',
  },
  {
    eyebrow: '03 · controller',
    title: 'Perception → decision',
    body: 'An organism senses only its surroundings. Fixed rules, a small evolved neural network or a table of values learned during life turns what it senses into a turn, a throttle and a bite.',
    accent: 'text-iris-300',
  },
  {
    eyebrow: '04 · a lifetime',
    title: 'Learning and memory',
    body: 'Evolution works across generations. Learning and memory work within one life and die with the organism. The lab shows the actual table of values and the actual remembered places.',
    accent: 'text-lumen-300',
  },
  {
    eyebrow: '05 · time',
    title: 'Rewind and branch',
    body: 'Every run is recorded. Return to a past moment, branch a new timeline from it with a drought or a meteor, and compare it with the original, which stays untouched.',
    accent: 'text-moss-300',
  },
  {
    eyebrow: '06 · research',
    title: 'Experiments you can trust',
    body: 'One factor, several conditions, many seeds. Independent runs are the unit of evidence: Welch and rank tests, effect sizes with intervals, survival analysis and a printable report.',
    accent: 'text-ember-300',
  },
];

const NAV_LINK = 'text-sm text-mist-300 transition-colors hover:text-lumen-300';

function ExternalLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noreferrer" className={NAV_LINK}>
      {children}
    </a>
  );
}

export function LandingPage() {
  return (
    <div className="relative isolate overflow-hidden">
      {/* microscope-reticle backdrop: purely decorative, contains no simulated organisms */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(ellipse_at_50%_-10%,rgb(34_211_192/0.16),transparent_60%),radial-gradient(ellipse_at_85%_80%,rgb(139_124_246/0.10),transparent_55%)]"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 -z-10 opacity-[0.07] [background-image:linear-gradient(rgb(169_184_200)_1px,transparent_1px),linear-gradient(90deg,rgb(169_184_200)_1px,transparent_1px)] [background-size:48px_48px] [mask-image:radial-gradient(ellipse_at_center,black,transparent_75%)]"
      />

      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <a href="/" className="flex items-center gap-3 text-mist-50" aria-label="GENESIS home">
          <GenesisMark size={30} />
          <GenesisWordmark className="text-sm" />
        </a>
        <nav
          aria-label="Primary"
          className="flex flex-wrap items-center justify-end gap-x-6 gap-y-2"
        >
          <Link to="/world" className={NAV_LINK}>
            Live lab
          </Link>
          <Link to="/experiments" className={NAV_LINK}>
            Experiments
          </Link>
          <ExternalLink href={LINKS.docs}>Documentation</ExternalLink>
          <ExternalLink href={LINKS.repository}>GitHub</ExternalLink>
          <BackendStatus />
        </nav>
      </header>

      <main>
        <section className="mx-auto flex max-w-6xl flex-col items-start gap-8 px-6 pt-20 pb-24 md:pt-28">
          <p className="eyebrow">artificial life · evolution · learning · measurement</p>
          <h1 className="max-w-4xl font-display text-5xl leading-[1.05] font-light text-mist-50 md:text-7xl">
            A living laboratory for <em className="text-lumen-300 not-italic">digital organisms</em>
            .
          </h1>
          <p className="max-w-2xl text-lg leading-relaxed text-mist-300">
            GENESIS simulates autonomous organisms with heritable genomes. They forage, compete,
            reproduce with mutation and die, steered by fixed rules, by an evolved neural network or
            by what they learn during life. Everything you observe comes from the implemented rules.
            Nothing is scripted to look alive.
          </p>
          <div className="flex flex-wrap items-center gap-4">
            <Link
              to="/world"
              className="inline-flex h-12 items-center rounded-lg bg-lumen-400 px-6 font-medium text-abyss-950 shadow-[var(--shadow-glow)] transition-colors hover:bg-lumen-300"
            >
              Enter the live lab
            </Link>
            <Link
              to="/experiments"
              className="inline-flex h-12 items-center rounded-lg border border-abyss-500 px-6 text-mist-100 transition-colors hover:border-lumen-500/60"
            >
              Design an experiment
            </Link>
            <a
              href={LINKS.repository}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-12 items-center rounded-lg border border-abyss-500 px-6 text-mist-100 transition-colors hover:border-lumen-500/60"
            >
              Source on GitHub
            </a>
          </div>
        </section>

        <section
          aria-labelledby="pillars-title"
          className="mx-auto max-w-6xl border-t border-abyss-600/60 px-6 py-20"
        >
          <h2 id="pillars-title" className="eyebrow mb-10">
            what the laboratory is made of
          </h2>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {PILLARS.map((pillar) => (
              <article key={pillar.title} className="panel p-6">
                <p
                  className={`font-mono text-[0.68rem] tracking-[0.2em] uppercase ${pillar.accent}`}
                >
                  {pillar.eyebrow}
                </p>
                <h3 className="mt-3 font-display text-xl text-mist-50">{pillar.title}</h3>
                <p className="mt-3 text-sm leading-relaxed text-mist-300">{pillar.body}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-6 pb-24">
          <div className="panel grid gap-6 p-8 md:grid-cols-[1fr_2fr]">
            <h2 className="font-display text-2xl text-mist-50">What GENESIS is not</h2>
            <p className="text-sm leading-relaxed text-mist-300">
              GENESIS does not create life or conscious beings. Its organisms are simplified
              computational models inspired by living systems. They do not feel, understand or
              intend; any claim about their behaviour must be backed by a measurement from a
              reproducible experiment.
            </p>
          </div>
        </section>
      </main>

      <footer className="border-t border-abyss-600/60">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-6 text-xs text-mist-500">
          <span>
            GENESIS · built by{' '}
            <a href={LINKS.author} className="hover:text-mist-300" target="_blank" rel="noreferrer">
              Walid Chyboub
            </a>{' '}
            · MIT license
          </span>
          <span className="font-mono">engine runs locally · no cloud services required</span>
        </div>
      </footer>
    </div>
  );
}
