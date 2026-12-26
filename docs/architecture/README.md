# Architecture documentation

| Document | Contents |
|---|---|
| [System overview](system-overview.md) | Context diagram, layers, dependency direction, runtime model, the three clocks, the trust boundary |
| [Module boundaries](module-boundaries.md) | What each package owns and imports; the patterns in use and what each is for |
| [Simulation loop](simulation-loop.md) | The phases of a tick and why they are in that order, determinism, conflicts, cost |

These documents describe the code as it is. What the engine computes is in
[`../algorithms`](../algorithms/README.md); why it is built this way is in
[`../decisions`](../decisions/README.md).
