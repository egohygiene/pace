#!/usr/bin/env python3
# Copyright 2026 Ego Hygiene
# SPDX-License-Identifier: MIT
"""Offline, single-consumer source planning over Pace's existing drift engine.

No provider, candidate-tree, application, publication or merge interface. Profile
validation checks declarations; it cannot grant native execution authority.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import types

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource

import plan_fleet_convergence as native
from observation_inputs import output

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "egohygiene.pace.organization-plan/v1alpha1"
INPUT_SCHEMA = "egohygiene.pace.organization-input/v1alpha1"
CATALOG_CONTRACT = "https://schemas.egohygiene.io/realm/consumer-workspace-catalog.v1.schema.json"
LIMIT = 2 * 1024 * 1024
TOTAL_LIMIT = 16 * 1024 * 1024
CONTRACTS = {
    "foundation_manifest": "https://egohygiene.io/schemas/holon/foundation-manifest.v1.schema.json",
    "current_lock": "egohygiene.pace.lock/v1",
    "desired_lock": "egohygiene.pace.lock/v1",
    "holon_plan": "holon.materialization-plan/v1",
}


class OrganizationError(ValueError):
    """Only fixed codes may escape this boundary; rejected private values may not."""


def require(condition, code="ORG-INPUT-REJECTED"):
    if not condition:
        raise OrganizationError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return sha(canonical(value))


def binding(value):
    return {"id": value["id"], "version": value["version"], "sha256": digest(value)}


def decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result)
            result[key] = value
        return result
    value = json.loads(raw, object_pairs_hook=unique,
                       parse_constant=lambda _: require(False))
    require(type(value) is dict)
    return value


def read(path):
    """Retain bounded regular-file bytes without following any path symlink."""
    path = Path(path).absolute()
    descriptor = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for component in path.parts[1:-1]:
            next_fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                              dir_fd=descriptor)
            os.close(descriptor)
            descriptor = next_fd
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=descriptor)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= LIMIT)
            raw = stream.read(LIMIT + 1)
            require(0 < len(raw) <= LIMIT)
            return raw
    finally:
        os.close(descriptor)


def relative(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", value)
            and not any(part in {".", "..", ".git"} for part in value.split("/")))
    return value


def owner_check(profile, distribution, state, *, source, as_of, public):
    pin = decode(read(ROOT / "contracts/portable-foundation-owner.v1alpha1.lock.json"))
    retained = {}
    for item in pin["files"]:
        raw = read(Path(source) / relative(item["path"]))
        require(sha(raw) == item["sha256"], "ORG-OWNER-PIN")
        retained[item["path"]] = raw
    # Compile retained verified source, never import a caller's timestamp-valid
    # .pyc. All schema reads use our private exact-byte copy, not reopened source.
    with tempfile.TemporaryDirectory(prefix="pace-pinned-owner-") as temporary:
        directory = Path(temporary)
        for name, raw in retained.items():
            target = directory / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        module = types.ModuleType("pace_pinned_portable_foundation")
        module.__file__ = str(directory / "tools/portable_foundation.py")
        exec(compile(retained["tools/portable_foundation.py"], module.__file__, "exec"), module.__dict__)
        result = module.validate(profile, distribution, state, as_of=as_of, public_output=public)
    require(result["valid"] is True and result["authority"] == "declarations-only"
            and result["adoption_authorized"] is False
            and result["publication_authorized"] is False, "ORG-OWNER-AUTHORITY")
    return result, {"repository": pin["repository"], "revision": pin["revision"],
                    "pin_sha256": digest(pin)}


def _observation(inputs, documents, profile, distribution, state, selected):
    document = documents[inputs["observation"]["path"]]
    contract = inputs["observation"]["contract"]
    if contract == native.OBSERVATORY_SCHEMA:
        return document
    pin = decode(read(ROOT / "contracts/observatory-organization-owner.v1alpha1.lock.json"))
    require(contract == pin["contract"])
    schemas = {}
    for ref in pin["files"]:
        raw = read(ROOT / ref["path"])
        require(sha(raw) == ref["sha256"])
        schema = decode(raw)
        schemas[schema["$id"]] = schema
    def offline(uri):
        raise NoSuchResource(ref=uri)
    registry = Registry(retrieve=offline).with_resources(
        (uri, Resource.from_contents(schema)) for uri, schema in schemas.items())
    require(Draft202012Validator(schemas[contract], registry=registry,
                                format_checker=FormatChecker()).is_valid(document))
    require(document["snapshot_id"] == "organization:" + digest({key: value for key, value in document.items() if key != "snapshot_id"}))
    context = document["context"]
    require(context["consumer"] == {"id": profile["id"], "kind": profile["kind"], "provider": profile["provider"]}
            and context["profile"] == binding(profile) and context["distribution"] == binding(distribution)
            and context["state_sha256"] == digest(state)
            and context["catalog"]["artifact"] == profile["repository_catalog"]
            and context["catalog"]["schema_uri"] == inputs["repository_catalog"]["contract"]
            and context["health_catalog"]["sha256"] == inputs["health_catalog"]["sha256"]
            and context["health_catalog"]["schema_uri"] == inputs["health_catalog"]["contract"]
            and context["as_of"] == inputs["assessment_as_of"]
            and context["visibility"] == inputs["visibility"] == document["visibility"])
    require(document["authority"] == {
        "read_only": True, "native_conformance": "not-verified", "source_authenticity": "not-verified",
        "adoption_authorized": False, "publication_authorized": False, "provider_writes_authorized": False})
    require({row["repository"] for row in document["repositories"]} == selected
            and all(row["consumer_id"] == profile["id"] for row in document["repositories"]))
    represented = {row["repository"]: row["represented_commit"] for row in document["repositories"]}
    require(len(represented) == len(document["repositories"]))
    health_rows = document["health"]["repositories"]
    require({row["repository"]["full_name"] for row in health_rows} == selected)
    for row in health_rows:
        commits = row["evidence"]["represented_commits"]
        if commits:
            require(commits == [represented[row["repository"]["full_name"]]])
    return document["health"]


def _public_admission(raw):
    """Public output recognizes sealed fictional packages only, before traversal."""
    pin = decode(read(ROOT / "contracts/organization-public-fixtures.v1alpha1.lock.json"))
    identity = {key: sha(value) for key, value in raw.items()}
    require(identity in pin["packages"], "ORG-INPUT-REJECTED")


def _native_inputs(inputs, profile, distribution, state, *, context):
    """Admit references into retained bytes before invoking the native planner."""
    require(inputs["consumer_id"] == profile["id"] and inputs["profile"] == binding(profile)
            and inputs["distribution"] == binding(distribution)
            and inputs["state_sha256"] == digest(state))
    selected = {item["repository"]["name"] for item in state["repositories"]}
    require(selected and len(selected) == len(state["repositories"]))
    source_refs = [inputs[key] for key in ("repository_catalog", "health_catalog", "manifest", "observation")]
    source_refs += inputs["native_inputs"]
    retained, documents, total = {}, {}, 0
    for ref in source_refs:
        path = relative(ref["path"])
        require(path not in retained)
        raw = read(Path(context) / path)
        total += len(raw)
        require(total <= TOTAL_LIMIT and sha(raw) == ref["sha256"])
        retained[path], documents[path] = raw, decode(raw)
    carrier = documents[inputs["repository_catalog"]["path"]]
    identity_index = _repository_catalog(inputs, documents, profile, selected)
    catalog = copy.deepcopy(documents[inputs["health_catalog"]["path"]])
    # Observatory index dialect does not require an explicit count. Derive only
    # cardinality for the existing native planner, never policy or class fields.
    if "repository_count" not in catalog:
        catalog["repository_count"] = len(catalog["repositories"])
    require(inputs["health_catalog"]["contract"] == "https://egohygiene.io/schemas/hygiene/repository-catalog.v1.schema.json"
            and inputs["health_catalog"]["adapter"] == "observatory-health-index-fields-only")
    identities = {item["full_name"]: item["visibility"] for item in identity_index["repositories"]}
    require(all(identities.get(item.get("full_name")) == item.get("visibility") for item in catalog.get("repositories", [])))
    manifest = documents[inputs["manifest"]["path"]]
    observation = _observation(inputs, documents, profile, distribution, state, selected)
    require(inputs["repository_catalog"]["sha256"] == profile["repository_catalog"]["sha256"])
    organization = carrier["provider"]["login"]
    require(isinstance(organization, str) and re.fullmatch(r"[a-z0-9][a-z0-9.-]*", organization))
    if profile["provider"] is not None:
        require(organization == profile["provider"]["login"])
    require(all(name.split("/")[0] == organization for name in selected))
    require(manifest.get("organization") == organization
            and observation.get("organization") == organization)
    require({item.get("full_name") for item in catalog.get("repositories", [])} == selected)
    require({item.get("repository") for item in manifest.get("repositories", [])} == selected)
    require({item.get("repository", {}).get("full_name")
             for item in observation.get("repositories", [])} == selected)
    require(all(item.get("visibility") in {"public", "private", "internal"}
                for item in catalog["repositories"]))
    require(inputs["visibility"] == profile["privacy"]["visibility"])
    # The native health index receives only explicitly available identity fields.
    # Realm does not assert Hygiene lifecycle or maturity; both remain unknown.
    require(observation.get("contract_version") == native.OBSERVATORY_VERSION)
    require(observation.get("as_of") == inputs["assessment_as_of"])
    refs = {ref["path"]: ref for ref in inputs["native_inputs"]}
    expected_paths = set()
    for row in manifest["repositories"]:
        name = row["repository"]
        require(all(dependency in selected for dependency in row["depends_on"]))
        for kind, contract in CONTRACTS.items():
            path = row[kind]
            if path is None:
                continue
            relative(path)
            require(path in refs and path not in expected_paths)
            expected_paths.add(path)
            ref, document = refs[path], documents[path]
            require(ref["repository"] == name and ref["kind"] == kind
                    and ref["contract"] == contract and document.get("repository") == name)
            if kind in {"current_lock", "desired_lock"}:
                require(document.get("schema") == contract)
    require(expected_paths == set(refs))
    caps = {cap["id"]: cap for cap in distribution["capabilities"]}
    actual = {(row["repository"]["name"], cap["id"])
              for row in state["repositories"] for cap in row["capabilities"]}
    mappings, mapped_locks = set(), set()
    desired_by_name = {row["repository"]: documents[row["desired_lock"]] for row in manifest["repositories"]}
    for mapping in inputs["capability_bindings"]:
        key = (mapping["repository"], mapping["capability_id"])
        require(key in actual and key not in mappings)
        mappings.add(key)
        cap = caps[mapping["capability_id"]]
        require(mapping["native_id"] == cap["native_id"])
        if mapping["mode"] == "owner-context":
            require(not mapping["lock_ids"] and mapping["contract_version"] is None)
            continue
        require(mapping["mode"] == "pace-lock" and mapping["lock_ids"])
        locks = {lock["id"]: lock for lock in desired_by_name[mapping["repository"]]["locks"]}
        for identifier in mapping["lock_ids"]:
            lock_key = (mapping["repository"], identifier)
            require(identifier in locks and lock_key not in mapped_locks)
            mapped_locks.add(lock_key)
            source = locks[identifier]["source"]
            require(source["owner"] == cap["producer"]["name"]
                    and source["version"] == cap["artifact"]["revision"]
                    and source["locator"] == cap["artifact"]["uri"]
                    and source["digest"]["value"] == cap["artifact"]["sha256"]
                    and {"id": locks[identifier]["compatibility"]["contract"],
                         "version": mapping["contract_version"]} in cap["contracts"])
    require(mappings == actual and mapped_locks == {
        (name, lock["id"]) for name, document in desired_by_name.items() for lock in document["locks"]})
    return manifest, catalog, observation, documents, organization


def _build_plan(profile_raw, distribution_raw, state_raw, inputs_raw, *, context,
               hygiene_source, audience="private"):
    require(audience in {"public", "private"})
    raw = {"profile": profile_raw, "distribution": distribution_raw,
           "state": state_raw, "inputs": inputs_raw}
    if audience == "public":
        _public_admission(raw)
    profile, distribution, state, inputs = map(decode, raw.values())
    schema = decode(read(ROOT / "schemas/organization-input.v1alpha1.schema.json"))
    require(Draft202012Validator(schema).is_valid(inputs))
    # Consumer/source bindings are checked before native code or diagnostics.
    manifest, catalog, observation, documents, organization = _native_inputs(
        inputs, profile, distribution, state, context=context)
    declaration, owner = owner_check(profile, distribution, state, source=hygiene_source,
                                     as_of=inputs["assessment_as_of"], public=audience == "public")
    native_result = native._build_plan_from_documents(
        manifest, catalog, observation, catalog_sha256=inputs["health_catalog"]["sha256"],
        input_loader=lambda path: documents[path], organization=organization)
    require(not native.validate_plan(native_result), "ORG-NATIVE-PLAN")
    context_binding = {
        "consumer": {"id": profile["id"], "kind": profile["kind"], "provider": profile["provider"]},
        "profile": binding(profile), "distribution": binding(distribution),
        "state_sha256": digest(state), "catalog": profile["repository_catalog"],
        "assessment_as_of": inputs["assessment_as_of"], "visibility": inputs["visibility"],
    }
    scope_sha = digest(context_binding)
    identifiers = {unit["unit_id"]: "consumer-upgrade:" + digest({"scope": scope_sha, "native_unit": unit["unit_id"]})
                   for unit in native_result["units"]}
    for unit in native_result["units"]:
        unit["native_unit_id"] = unit["unit_id"]
        unit["unit_id"] = identifiers[unit["native_unit_id"]]
        unit["depends_on"] = [identifiers[item] for item in unit["depends_on"]]
        unit["consumer_id"] = profile["id"]
        unit["context_sha256"] = scope_sha
    result = {
        "schema_version": SCHEMA, "authority": "source-planning-only",
        "context": context_binding, "sources": {
            "owner": owner, "inputs_sha256": sha(inputs_raw),
            "profile_input_sha256": sha(profile_raw), "distribution_input_sha256": sha(distribution_raw),
            "state_input_sha256": sha(state_raw), "references": source_refs(inputs),
            "native_contracts": native_result["sources"],
            "capability_bindings": inputs["capability_bindings"],
        },
        "declaration_check": declaration,
        "qualification": {"owner_context_capabilities": sorted({item["capability_id"] for item in inputs["capability_bindings"] if item["mode"] == "owner-context"}), "catalog": "realm-workspace-identity-index-only", "native_conformance": "not-verified",
                          "artifact_integrity": "catalog-and-native-input-bytes-only",
                          "candidate_verification": "not-performed", "recovery": "not-qualified",
                          "private_canary": "not-performed"},
        "execution": {"apply_authorized": False, "proposal_authorized": False,
                      "publication_authorized": False, "merge_authorized": False},
        "policy": native_result["policy"], "review": native_result["review"], "summary": native_result["summary"],
        "units": native_result["units"],
    }
    result["plan_digest"] = digest(result)
    require(not validate_plan(result), "ORG-OUTPUT-REJECTED")
    return result


def validate_plan(value):
    """Check closed source output, context-scoped IDs and unchanged native drift."""
    try:
        schema = decode(read(ROOT / "schemas/organization-plan.v1alpha1.schema.json"))
        require(Draft202012Validator(schema).is_valid(value))
        payload = {key: item for key, item in value.items() if key != "plan_digest"}
        require(value["plan_digest"] == digest(payload))
        context = value["context"]
        consumer = context["consumer"]
        require(consumer["id"] == context["profile"]["id"]
                and consumer["provider"] is not None
                and consumer["kind"] == consumer["provider"]["kind"])
        require(value["declaration_check"]["authority"] == "declarations-only"
                and value["declaration_check"]["adoption_authorized"] is False
                and value["declaration_check"]["publication_authorized"] is False)
        scope = digest(context)
        reverse = {unit["unit_id"]: unit["native_unit_id"] for unit in value["units"]}
        units = copy.deepcopy(value["units"])
        for unit in units:
            repository = unit["repository"]
            require(repository.split("/")[0] == consumer["provider"]["login"])
            require(unit["foundation_manifest"]["repository"] == repository
                    and unit["current_lock"]["repository"] == repository
                    and unit["desired_lock"]["repository"] == repository)
            require(not native._ownership_errors(unit["desired_lock"], repository)
                    and not native._ownership_errors(unit["current_lock"], repository))
            require(unit["consumer_id"] == value["context"]["consumer"]["id"]
                    and unit["context_sha256"] == scope
                    and unit["unit_id"] == "consumer-upgrade:" + digest({"scope": scope, "native_unit": unit["native_unit_id"]}))
            unit["unit_id"] = unit.pop("native_unit_id")
            unit["depends_on"] = [reverse[item] for item in unit["depends_on"]]
            del unit["consumer_id"], unit["context_sha256"]
        restored = {"schema": native.PLAN_SCHEMA, "sources": value["sources"]["native_contracts"],
                    "policy": value["policy"], "review": value["review"],
                    "summary": value["summary"], "units": units}
        restored["plan_digest"] = native.digest(restored)
        require(not native.validate_plan(restored))
        return []
    except Exception:
        return ["ORG-OUTPUT-REJECTED"]


def build_plan(*args, **kwargs):
    try:
        return _build_plan(*args, **kwargs)
    except Exception:
        raise OrganizationError("ORG-INPUT-REJECTED") from None


def _repository_catalog(inputs, documents, profile, selected):
    pin = decode(read(ROOT / "contracts/realm-consumer-catalog.v1.lock.json"))
    schema_raw = read(ROOT / pin["schema_path"])
    require(sha(schema_raw) == pin["schema_sha256"])
    schema = decode(schema_raw)
    ref = inputs["repository_catalog"]
    require(ref["contract"] == schema["$id"] == pin["contract"])
    catalog = documents[ref["path"]]
    require(Draft202012Validator(schema).is_valid(catalog))
    require(catalog["consumer_id"] == profile["id"]
            and catalog["provider"] == profile["provider"]
            and catalog["revision"] == profile["repository_catalog"]["revision"]
            and catalog["visibility"] == profile["repository_catalog"]["visibility"]
            and catalog["visibility"] == inputs["visibility"])
    names = [item["full_name"] for item in catalog["repositories"]]
    require(len(set(name.casefold() for name in names)) == len(names) and set(names) == selected)
    by_name = {item["full_name"]: item for item in catalog["repositories"]}
    require(ref["adapter"] == "realm-workspace-identity-index")
    return {"schema_version": native.CATALOG_SCHEMA_VERSION,
            "organization": catalog["provider"]["login"], "repository_count": len(names),
            "repositories": [{"full_name": name, "visibility": by_name[name]["visibility"],
                              "lifecycle": None, "maturity": None} for name in sorted(names)]}


def source_refs(inputs):
    return {key: inputs[key] for key in ("repository_catalog", "health_catalog", "manifest", "observation", "native_inputs")}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("profile", "distribution", "state", "inputs", "hygiene-source", "output"):
        parser.add_argument("--" + argument, required=True)
    parser.add_argument("--audience", choices=("private", "public"), default="private")
    args = parser.parse_args(argv)
    try:
        result = build_plan(*(read(Path(getattr(args, key))) for key in ("profile", "distribution", "state", "inputs")),
                            context=Path(args.inputs).absolute().parent,
                            hygiene_source=Path(args.hygiene_source), audience=args.audience)
        output(result, Path(args.output))
        print(json.dumps({"valid": True, "authority": "source-planning-only", "execution_authorized": False}))
        return 0
    except Exception:
        # One response for missing, denied, foreign, stale or malformed private
        # input. No filenames, consumer names, source errors or traceback escape.
        print(json.dumps({"valid": False, "diagnostics": ["ORG-INPUT-REJECTED"]}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
