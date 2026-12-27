# ADR-0014: A page asks the engine for each frame

- **Status:** accepted
- **Date:** 2026-12-27

## Context

Frames are published at up to thirty a second and the latest state wins
([decision 0005](0005-separate-simulation-and-rendering-rates.md)). The session kept one frame
for each viewer: a viewer that read its socket slowly held the server back through the socket
itself, and was sent the latest frame when it read again.

A browser does not read slowly. It takes every message off the socket as it arrives and hands
them to the page one after another, whether or not the page has had time for the one before.
For a page slower than the stream nothing was ever skipped: the frames waited inside the
browser and the page showed each in turn, a world further and further in the past. With the
page's processor made six times slower, the page was up to 151 ticks behind the engine and
showed a pause 3.2 to 3.8 seconds after the click
([performance](../research/performance.md#a-page-slower-than-the-stream)). The browser tests
failed on the runner of continuous integration with the same picture: a world that had
been paused, and a page that went on saying "running" for more than fifteen seconds.

## Problem

How is a page that is slower than the stream kept close to the engine?

## Considered alternatives

1. **The page keeps only the latest message** and reads it when it gets to it. Nothing
   changes on the server, but every frame is still encoded, sent and received, the order in
   which a browser runs a page's waiting work is its own business, and a frame that is thrown
   away unread takes with it what it said only once.
2. **The server slows down for a viewer that reports being late.** A control loop with a
   threshold and a delay, which misfires on a machine that is briefly busy.
3. **The page asks for each frame.** It is sent the next one only when it has dealt with the
   last, and that one is the latest. No clock and no threshold is involved.

## Decision

Alternative 3. A viewer that opens the stream with `?paced=true` is sent the world and one
frame, and from then on a frame each time it sends `next`. However often it asks, it is owed
one frame at most. The lab's page asks at the end of its handling of a frame, even when a
listener failed on it. A viewer that does not ask to set its pace is sent frames as they are
made, as before: a program that reads slowly is still held back by its socket.

Skipping is now ordinary, so what a frame says only once can no longer travel with that
frame alone. Each viewer keeps the changed world and the events that began (the last 64)
until it has been sent them, and a reset forgets them.

## Reasons

- Six times slower, the page stays within 28 ticks of the engine, draws twice as many
  pictures and shows a pause in 0.3 to 0.7 seconds.
- A page at its real speed receives and draws as much as before.
- The engine sends a slow page only what it will show.
- The same code runs on a quiet machine and a busy one: nothing is timed.

## Trade-offs

- The stream goes on only as long as the page answers. One short message goes back for every
  frame.
- Over a slow connection the rate is bounded by the round trip: at 100 ms there and back, ten
  frames a second. GENESIS serves the machine it runs on, where the round trip is under a
  millisecond.
- A viewer that skips frames is not shown where the births and deaths of their ticks took
  place. Those marks are only drawn; the counts in the metrics are complete.
- The engine still encodes a frame after every batch, whoever is ready for it.

## Reconsider when

The lab is served to browsers far from the engine, where one frame per round trip is too
few: the viewer would then be owed a small window of frames instead of one. Or something
joins the stream that must not be skipped, which needs a message of its own and not a frame.
