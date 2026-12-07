---
schema: aether.architecture-document/v1
id: pace-architecture
title: Pace Architecture
kind: architecture-document
version: 0.1.0
status: provisional
owners:
  - egohygiene
created: 2026-08-19
updated: 2026-09-02
governed_by:
  - architecture-architecture
depends_on:
  - pace-foundations
  - pace-system
related:
  - pace-purpose
  - pace-vision
  - pace-principles
  - pace-pillars
supersedes: []
---

# Pace Architecture

## Purpose and scope

Pace uses a layered, contract-driven architecture. This document owns structural boundaries, dependency direction, integration rules, and current-to-target evolution. Logical responsibilities remain canonical in [SYSTEM.md](SYSTEM.md).

## Layer model

1. **Intent and contracts** — identity, policy, specifications, schemas, and accepted decisions.
2. **Domain** — canonical concepts and pure domain behavior.
3. **Application** — planning, orchestration, use cases, and state transitions.
4. **Adapters** — filesystems, providers, frameworks, renderers, and external tools.
5. **Interfaces** — CLI, library, site, reports, generated artifacts, and automation contracts.
6. **Evidence** — tests, diagnostics, provenance, manifests, and health projections.

Dependencies point inward toward stable contracts and domain behavior. External details do not become canonical domain truth.

## Structural view

```mermaid
flowchart LR
  S1[Repository inventory reader]
  S2[Desired-state resolver]
  S3[Drift engine]
  S4[Reconciliation planner]
  S5[Change applier]
  S6[Override registry]
  S7[Reporting adapter]
  S1 --> S2
  S2 --> S3
  S3 --> S4
  S4 --> S5
  S5 --> S6
  S6 --> S7
```

The diagram is conceptual. [SYSTEM.md](SYSTEM.md) remains authoritative for responsibilities and implementation evidence determines current availability.

## Implemented lock-validation slice

```text
schemas/pace-lock-v1.schema.json  # closed desired-state contract
examples/pace.lock.json           # six-kind conformance example
scripts/validate_lock.py          # offline independent validator
tests/test_validate_lock.py       # adversarial contract evidence
.github/workflows/validate.yml    # least-privilege validation gate
```

The validator is deliberately independent from future source resolvers and
updaters. It reads one lock, validates immutable provenance, ownership,
compatibility, rollback, and exception time bounds, and emits evidence without
network or write capabilities.

## Implemented repository-presentation planning slice

```text
examples/repository-presentation.inventory.json  # privacy-safe observed fleet snapshot
schemas/repository-presentation-*-v1.schema.json  # inventory, plan, review, proposal contracts
scripts/plan_repository_presentation.py           # deterministic no-write planner and review gate
tests/test_repository_presentation_rollout.py     # privacy, integrity, and authority evidence
docs/repository-presentation-rollout.md           # operator workflow and rollback boundary
```

The planner is a pure adapter over checked observed state. It has no GitHub
client, credential input, consumer filesystem access, or pull-request write
port. Its proposal output binds one repository, represented commit, README blob,
Egolint report, reviewed plan, immutable contract set, and rollback snapshot.
An external authorized operator may consume that artifact only after the review
boundary; application remains outside this slice.

## Implemented fleet convergence slice

```text
Hygiene catalog + Holon manifest + Pace current/desired locks
                         +
          Observatory organization-health snapshot
                         |
                         v
 deterministic drift -> ordered repository units -> exact review
                         |
                         v
        bounded candidate verification -> one upgrade PR
```

`scripts/plan_fleet_convergence.py` activates the general inventory reader,
desired-state resolver, drift engine, reconciliation planner, and a deliberately
narrow GitHub adapter. Observatory supplies observation; Pace does not scan.
Holon supplies exact generated-file plans and rendering; Pace verifies the
resulting candidate rather than reproducing the materializer. The adapter can
create one non-default branch and pull request only when the remote base still
equals the represented commit and the local diff exactly equals the reviewed
allowlist. Merge remains outside the adapter.

## Portable organization source planning

`scripts/plan_organization_convergence.py` admits a single explicit Hygiene
consumer context, a pinned Realm identity catalog, matched Observatory health
and repository-bound native manifests/locks/plans. It calls the shared native
`_build_plan_from_documents` drift/order engine over retained verified bytes.
The new alpha output preserves source qualification gates and consumer-scoped
unit IDs; it is rejected by the existing v1 proposal interface. Existing native
producer contracts and v1 Ego Hygiene defaults retain their identity and scope.
See [the source checkpoint and remaining gates](docs/organization-convergence.md).

## Bounded label adoption preview

The [Aether label checkpoint](docs/label-rollout.md) consumes an explicit captured
inventory and source-pinned Relay planner. Pace retains adoption/coverage evidence
and an advisory universal-label comparison; `.github` owns enrollment/taxonomy and
Relay owns canonical planning and mutation. Missing enrollment remains blocked.
The adapter is offline and supplies no new scanner, apply port, or fleet authority.

## Repository Intelligence adoption projection

`scripts/project_intelligence_adoption.py` consumes exact public Hygiene
membership and the immutable .github source inventory. It projects independent
adoption stages and proposed owner-issue handoffs under a closed source-only
contract. Source declarations never stand in for model artifacts, deployment,
live verification, eligibility or human disposition. Input byte authentication
precedes identity joining; unknown stages cannot be promoted through this
profile. The [dated checkpoint and operator guide](docs/intelligence-adoption.md)
record its unqualified runtime boundary. This adapter performs no scan, build,
provider operation or application.

## Dependency rules

- Sibling domain capabilities integrate through versioned public contracts, not direct access to internals.
- Generated artifacts never become the canonical source unless an accepted decision explicitly changes ownership.
- Provider and platform adapters depend on application ports; core behavior does not depend on a provider implementation.
- Read, plan, apply, verify, publish, and recover remain separate authority boundaries when consequential.
- Cross-repository references use releases, immutable commits, schemas, packages, or documented APIs rather than mutable default-branch assumptions.

## Ecosystem interfaces

- Hygiene rules
- Empathy templates
- Holon manifests
- Aether bundles
- Relay automation
- Observatory health

## Deployment and portability

The architecture favors independently usable local and self-hosted operation. Optional managed services may add availability, collaboration, support, and hosted infrastructure without becoming the canonical holder of portable state.

## Evidence and uncertainty

- **Observed:** Pace owns a versioned dependency-lock validator, a general
  deterministic convergence planner, exact partial-fleet review records,
  bounded candidate verification, an idempotent one-PR GitHub adapter, and the
  specialized repository-presentation rollout planner. It consumes pinned
  sibling contracts and does not merge or mutate a default branch.
- **Decided for this draft:** The repository owns the bounded concern described here and participates through versioned contracts.
- **Proposed:** Target systems and later roadmap phases remain proposals until accepted and implemented.
- **Open question:** Which parts of this draft should become active in the first independently versioned release?
