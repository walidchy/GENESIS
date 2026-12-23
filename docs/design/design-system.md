# GENESIS design system

The interface should feel like a **research laboratory observing living matter**: dark water,
bioluminescence, precise instruments. It deliberately avoids the generic "AI dashboard" look
(purple gradients, glassy cards everywhere, neon on every element).

Tokens live in `frontend/src/styles/index.css` (`@theme`, Tailwind CSS v4).

## Colour roles

| Token family | Hex (500) | Meaning | Used for |
|---|---|---|---|
| `abyss` | `#2a3b50` (scale 950–400) | the medium organisms live in | backgrounds, surfaces, borders |
| `mist` | `#657790` (scale 50–500) | neutral information | text, secondary labels |
| `lumen` | `#22d3c0` | life signal, live data | primary actions, selection, live state |
| `moss` | `#5fcf6b` | growth | births, healthy energy, success |
| `iris` | `#8b7cf6` | neural computation | neural inspector, AI-related accents |
| `ember` | `#ff8a3d` | heat, hazard | warnings, hazards, high temperature |
| `alarm` | `#ff4d6d` | loss | deaths, errors, extinction |

Rules:

1. Colour encodes meaning. A green number means growth, never "just decoration".
2. Gradients are reserved for physical phenomena (glow of an organism core, terrain).
3. Text contrast on `abyss-900`: `mist-100` (≈ 14:1) for body text, `mist-400` (≈ 5.6:1) minimum
   for secondary text.

## Typography

| Role | Family | Why |
|---|---|---|
| Display (`font-display`) | Fraunces Variable | soft, organic serif — "living" headlines |
| Interface (`font-sans`) | IBM Plex Sans | technical, highly legible UI text |
| Data (`font-mono`, `.data`) | IBM Plex Mono | tabular figures for measurements and IDs |

Fonts are self-hosted through `@fontsource` packages: no external font CDN, works offline.

## Components

| Component | File | Notes |
|---|---|---|
| `Button` | `components/ui/Button.tsx` | variants `primary` (lumen glow), `secondary`, `ghost`, `danger`; sizes `sm/md/lg` |
| `Badge`, `StatusDot` | `components/ui/Badge.tsx` | tone = colour role; `live` pulses for streaming data |
| `Panel`, `Stat`, `Kbd` | `components/ui/Panel.tsx` | `.panel` surface with blur; `Stat` for measurements with units |

## Motion

- Motion mirrors simulation state (organisms move because the simulation moved them).
- Decorative motion is slow (≥ 4 s cycles) and disabled under `prefers-reduced-motion`.
- Camera transitions ease in/out and never exceed ~1.2 s to avoid motion sickness.
