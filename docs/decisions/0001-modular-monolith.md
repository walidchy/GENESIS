# ADR-0001: Modular monolith

- **Status:** accepted
- **Date:** 2026-12-23

## Context

GENESIS is built and maintained by one developer on a Windows laptop (i5-12th gen, 16 GB RAM,
no dedicated GPU). It combines a CPU-bound simulation, an HTTP API, live streaming and a
database. It must be easy to run, debug and learn from.

## Problem

How should the backend be decomposed?

## Considered alternatives

1. **Microservices** (simulation service, API gateway, analytics service, message broker) —
   independent scaling, but network hops in the hot path, distributed debugging, several
   processes to start, and infrastructure (Kafka/Kubernetes) that the workload does not need.
2. **Unstructured single application** — simplest start, but the simulation would quickly
   become entangled with HTTP handlers and ORM objects, destroying testability and determinism.
3. **Modular monolith** — one process, strict internal package boundaries, dependency rule
   enforced by a test.

## Decision

Modular monolith (alternative 3).

## Reasons

- One process to launch (`Start-GENESIS.bat`), one debugger session.
- The simulation runs in-process: frames are NumPy arrays handed to the WebSocket layer
  without serialization between services.
- Package boundaries + an architecture test give most of the decoupling benefits of services.

## Trade-offs

- The API and the simulation share one machine's CPU. Heavy batch experiments use a small
  process pool to avoid starving interactive sessions.
- Horizontal scaling across machines is not possible without further work.

## Reconsider when

- Multiple users need to run experiments concurrently on shared infrastructure, or
- batch experiment throughput needs more than one machine.
