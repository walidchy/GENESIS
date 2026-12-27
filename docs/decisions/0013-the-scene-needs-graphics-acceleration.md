# ADR-0013: The 3D scene is drawn only with graphics acceleration

- **Status:** accepted
- **Date:** 2026-12-26

## Context

The lab shows a world as a 3D scene, with a flat map in its place for a browser without WebGL
([decision 0002](0002-2d-simulation-3d-rendering.md)). A browser without graphics
acceleration is a third case: a virtual machine, a remote desktop, acceleration turned off in
the settings, the Linux runner of continuous integration. It still offers WebGL and draws it
with the processor.

The first run of the browser tests on such a runner failed: a world that had been asked to
pause went on showing "running" for more than fifteen seconds. Measured on the development
laptop with a browser started with `--disable-gpu`, the scene at its lightest level drew 9 to
20 pictures a second, a click took one to two seconds to be handled, and the engine in the
server beside it fell from 39 ticks a second to about 4
([performance](../research/performance.md#a-browser-that-draws-in-software)).

## Problem

What should a browser that draws in software show?

## Considered alternatives

1. **The scene, at its lightest level** — what happened before. The level already steps down
   while the frame rate stays low, but the lowest level is the one measured above.
2. **Step down once more, to the flat map, when the frame rate stays low** — covers a slow
   graphics processor too, but only decides after seconds of the bad experience, and a
   threshold on time misfires on a machine that is briefly busy.
3. **Ask the browser, before anything is built** — a context requested with
   `failIfMajorPerformanceCaveat` is refused by a browser whose acceleration is turned off.
   It is one question with a yes or a no, asked before Three.js is downloaded.
4. **Let the user choose** — a switch for a mode that the measurement shows to be unusable.

## Decision

Alternative 3. The page asks once, in `scene/graphics.ts`. With a no it shows the flat map and
never loads the scene. If the browser takes the context away later (a graphics reset), the
flat map takes over at once and the scene is tried once more a few seconds afterwards.

The browser's yes is not taken alone. Edge started with `--use-angle=swiftshader` grants the
context and draws it in software, so the page also reads the name of what would draw, and
counts SwiftShader, Mesa's llvmpipe and softpipe, the Basic Render Driver of Windows and
Apple's software renderer as a no.

## Reasons

- The flat map in the same software browser let the engine reach 66 ticks a second, handled a
  click in 0.1 s and held the main thread for nothing.
- No timing is involved, so the answer is the same on a quiet machine and a busy one, and the
  same in a test as in use.
- A browser without acceleration no longer downloads the 590 kB of Three.js it will not use.

## Trade-offs

- A graphics processor that is real but slow still gets the scene. The rendering levels are
  what answers that case.
- Nobody can ask for the scene in a software browser, not even to look at it once.
- A software renderer under a name the page does not know is given the scene.
- The runner of continuous integration has no graphics processor, so the browser tests there
  are started with `GENESIS_E2E_SOFTWARE=1` and exercise the flat map, with one test that the
  flat map is what such a browser gets. The scene is exercised by the same suite on a machine
  with acceleration, and the same variable shows at a desk what the runner sees.

## Reconsider when

A software renderer draws the scene at 30 pictures a second without slowing the engine, or the
tests run where a graphics processor is available and the two views need not be told apart.
