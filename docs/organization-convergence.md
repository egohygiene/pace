# Organization-scoped source convergence

Pace can now plan one explicitly selected consumer organization or GitHub User
from pinned portable declarations and native inputs. This proposed alpha adapter
reuses the existing lock validation, drift, risk and dependency-order engine.
The original Ego Hygiene v1 CLI and closed schemas retain their existing scope.

The output is useful advisory drift, with exact previous and desired locks,
native exceptions, unknown/stale evidence blockers and repository dependencies.
It has no candidate, provider, proposal, application or merge interface. Its
`egohygiene.pace.organization-plan/v1alpha1` output is rejected by the legacy
proposal validator. A source-preview platform can produce a source plan; this
does not qualify its artifacts or authorize adoption.

## Reproduce the shared source checkpoint

Install the adapter's optional dependency and supply an exact Hygiene source
checkout at `567ec67757feb259a932a8967af75efc7c6ac681`. Only its four pinned
portable-validator/schema files are admitted. Their retained source bytes are
compiled in a private temporary schema tree; caller bytecode caches and later
changes to that checkout cannot substitute executable bytes or schemas.

```sh
python3 -m pip install -r requirements-organization.txt
python3 -B scripts/plan_organization_convergence.py \
  --profile examples/organization-convergence/external/profile.json \
  --distribution examples/organization-convergence/external/distribution.json \
  --state examples/organization-convergence/external/state.json \
  --inputs examples/organization-convergence/external/inputs.json \
  --hygiene-source /path/to/pinned-hygiene \
  --audience private --output /tmp/new-organization-plan.json

PACE_HYGIENE_SOURCE=/path/to/pinned-hygiene \
  python3 -B -m unittest discover -s tests -p 'test_*.py' -v
```

The output must be a new file. It is created exclusively with mode `0600`, even
under a permissive umask, and is never printed to stdout. Missing, foreign,
stale, malformed and denied private inputs produce the same fixed diagnostic
and no output file. Inputs reject duplicate JSON keys, nonfinite numbers,
symlinks, nonregular files, traversal, unknown fields/contracts and byte-budget
violations. Local paths locate files; they never establish consumer identity.

The external fixture's profile, distribution, state and catalog are **byte for
byte the same fictional private source bundle** used by Realm #36 and Observatory
#17. The default input consumes Observatory's sealed organization snapshot,
validates its pinned schemas offline, and matches its consumer, canonical
profile/distribution/state bindings, Realm catalog artifact, native health
catalog and represented repository commits. It produces one native unit ready
for review and two blocked units. The shared unit retains its dependency on a
blocked private unit; that dependency does not become execution permission.

`source-health.inputs.json` demonstrates separately declared native alpha.1
health intake: two units ready for review and one unknown-evidence blocker.
The personal fixture uses a GitHub User and the same short repository names in
an independent scope. Existing v1 examples/tests retain the Ego Hygiene dogfood
source path. These are source fixtures, not actual downstream inventory or
private adoption receipts. Their `private` labels exercise local handling; all
checked-in names and captures are fictional.

## Contracts and ownership

The Hygiene profile's `repository_catalog` is an opaque immutable artifact
reference. The supported payload here is the separately versioned proposed
Realm contract:

`https://schemas.egohygiene.io/realm/consumer-workspace-catalog.v1.schema.json`

Its owner schema is pinned independently. It supplies identity, provider,
visibility and archive observations. It does not supply repository class,
security policy, native desired state or maturity. An explicit additional
Observatory health-index catalog supplies the native fields needed by that
owner's existing health model. Its original bytes and hash stay separate from
the Realm artifact and canonical profile hash. The adapter derives only a
missing repository count for the legacy drift engine. External index payloads
are not asserted to conform to Hygiene's current Ego Hygiene catalog instance.

Native foundation manifests, current/desired Pace locks and optional Holon plans
remain explicit repository-bound references. Every file is read once into
retained bounded bytes; the same bytes are hashed and parsed. All selected
repositories, dependencies, target owners and evidence must belong to the
selected namespace. Current and desired locks are wrapped by exact consumer,
profile, distribution and input bindings in the organization plan; legacy locks
are not silently redefined.

The shared actual source-preview distribution has eight selected capabilities.
This checkpoint maps its architecture-context selection to native Pace locks,
checking the producer, artifact revision, SHA-256 and compatibility contract.
The other seven remain explicit `owner-context` mappings with no fabricated
Pace lock, applicability decision or adoption claim. Native exceptions survive
unchanged. Hygiene's declaration diagnostics, including source-preview and
unavailable selections, remain separate from source-adapter admission.

Profile/distribution/state bindings use canonical UTF-8 JSON SHA-256 (sorted
keys, compact separators, no newline). Artifact and native input references use
the SHA-256 of the exact retained file bytes. Consumer-scoped unit identifiers
include the complete context digest, so even identical native inputs cannot
collapse independent consumers into one plan.

The default audience is local/private. Arbitrary public projection is refused
before native source traversal. The public-fixture admission list is currently
empty; adding a reviewed public fixture requires a new exact source-package
pin. Declared public visibility alone never authorizes publication.

## Remaining acceptance under Pace #24

This draft does not close the parent issue. It does not compare and authorize a
complete released distribution upgrade, translate every native capability,
materialize files, verify a candidate tree, qualify recovery, or propose a real
private Incompris upgrade. Those require available compatible owner artifacts,
reviewed native mappings, repository-specific exception/override treatment and
a separately authorized real canary. Source plans retain previous locks as
evidence; they are not a qualified rollback operation. No automatic merge is
part of Pace's convergence model.

The source suite requires `PACE_HYGIENE_SOURCE` for the owner integration cases;
without it those cases explicitly skip. CI supplies the immutable public owner
checkout and pinned JSON Schema dependency. Seven pre-existing optional Relay
planner tests remain dependent on their separate optional runtime.
