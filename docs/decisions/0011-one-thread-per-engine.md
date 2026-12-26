# ADR-0011: A live engine is used by one thread at a time, for the whole of a step

- **Status:** accepted
- **Date:** 2026-12-25

## Context

A live session owns one engine. Requests arrive on the event loop: step, inspect an organism,
save a snapshot, branch a timeline, send a frame. The engine's work is blocking NumPy code, so
it runs in a worker thread and the event loop awaits it. The engine is not thread-safe: a step
replaces arrays that an inspection reads.

A test of the WebSocket stream failed about once in seven loaded runs. The session released
its lock when the *awaiting coroutine* was cancelled, while the worker thread was still inside
the engine; the next request then started a second thread on the same engine.

## Problem

Who owns the lock: the request that asked for the work, or the work itself?

## Considered alternatives

1. **`async with lock` around the awaited call** — the usual idiom, and the bug: cancelling
   the request releases the lock although the thread goes on.
2. **Make the engine thread-safe** — locks inside array code would cost every tick and still
   leave readers seeing a half-updated world.
3. **Tie the lock to the thread's lifetime** — acquire before the thread starts, release in a
   callback when it has finished, and shield the awaiting coroutine from cancellation.

## Decision

Alternative 3, in `Session.run`. The lock is released by the worker's done-callback and by
nothing else. The stream handler's cleanup is shielded in the same way, so a closing
connection waits for its helper tasks instead of abandoning them.

## Reasons

- The invariant is now stated where it can be read: at most one thread is inside a session's
  engine, from the first instruction of a step to the last.
- Cancellation stays cheap for the client and can no longer be seen by the engine.
- After the change the same loaded test passed 64 times in a row.

## Trade-offs

- A cancelled request's work still runs to its end; a long step cannot be interrupted, only
  waited for.
- Every engine access must go through `Session.run`. Code that touches a session's engine
  directly from the event loop reintroduces the race.

## Reconsider when

A single step grows long enough that waiting for it hurts responsiveness. The answer is then a
cooperative stop inside the step, not an earlier release of the lock.
