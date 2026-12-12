# Copyright 2026 Ego Hygiene
# SPDX-License-Identifier: MIT
"""Source qualification; supply the exact owner checkout for integration cases."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import plan_organization_convergence as adapter

FIXTURES = ROOT / "examples/organization-convergence"
OWNER = os.environ.get("PACE_HYGIENE_SOURCE")


def put(path, value):
    path.write_bytes(json.dumps(value, sort_keys=True, indent=2).encode() + b"\n")


class LocalBoundaryTests(unittest.TestCase):
    def test_file_and_parent_symlinks_and_fifo_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "file").write_text("{}")
            (root / "link").symlink_to(root / "file")
            (root / "alias").symlink_to(root, target_is_directory=True)
            os.mkfifo(root / "fifo")
            for path in [root / "link", root / "alias/file", root / "fifo"]:
                with self.subTest(path=path.name), self.assertRaises((OSError, adapter.OrganizationError)):
                    adapter.read(path)

    def test_duplicate_keys_nonfinite_and_traversal_are_refused(self):
        for raw in [b'{"x":1,"x":2}', b'{"x":NaN}']:
            with self.assertRaises(adapter.OrganizationError):
                adapter.decode(raw)
        for value in ["../source", "/source", "a/../source", ".git/config", "a//b"]:
            with self.assertRaises(adapter.OrganizationError):
                adapter.relative(value)


@unittest.skipUnless(OWNER, "set PACE_HYGIENE_SOURCE to the pinned Hygiene source for integration qualification")
class OrganizationConvergenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / "consumer"
        shutil.copytree(FIXTURES / "external", self.directory)

    def load(self, name):
        return json.loads((self.directory / name).read_bytes())

    def inputs(self, name="inputs.json"):
        return self.load(name)

    def update(self, path, value, *, input_name="inputs.json"):
        put(self.directory / path, value)
        inputs = self.inputs(input_name)
        for ref in [inputs[key] for key in ("repository_catalog", "health_catalog", "manifest", "observation")] + inputs["native_inputs"]:
            if ref["path"] == path:
                ref["sha256"] = adapter.sha((self.directory / path).read_bytes())
        put(self.directory / input_name, inputs)

    def build(self, *, directory=None, input_name="inputs.json", audience="private", owner=None):
        directory = directory or self.directory
        return adapter.build_plan(*(adapter.read(directory / name) for name in
            ("profile.json", "distribution.json", "state.json", input_name)),
            context=directory, hygiene_source=Path(owner or OWNER), audience=audience)

    def rejected(self, **kwargs):
        with self.assertRaisesRegex(adapter.OrganizationError, "^ORG-INPUT-REJECTED$"):
            self.build(**kwargs)

    def test_real_owner_common_observatory_bridge_is_deterministic_and_non_executable(self):
        first = self.build()
        self.assertEqual(first, self.build())
        self.assertEqual(adapter.validate_plan(first), [])
        self.assertEqual(first["summary"]["dispositions"], {"blocked": 2, "ready_for_review": 1})
        self.assertIn("PF-SOURCE-PREVIEW", first["declaration_check"]["diagnostics"])
        self.assertEqual(len(first["qualification"]["owner_context_capabilities"]), 7)
        self.assertFalse(any(first["execution"].values()))
        self.assertTrue(adapter.native.validate_plan(first))
        with self.assertRaises(adapter.native.ContractError):
            adapter.native.build_proposal(first, {}, "unreviewed")
        shared = next(unit for unit in first["units"] if unit["repository"].endswith("/shared"))
        self.assertTrue(shared["depends_on"])
        self.assertEqual(shared["current_lock"]["locks"][0]["exception"], shared["desired_lock"]["locks"][0]["exception"])

    def test_user_and_organization_with_same_repository_names_are_isolated(self):
        organization = self.build()
        user = self.build(directory=FIXTURES / "personal")
        self.assertEqual(user["context"]["consumer"]["kind"], "User")
        self.assertFalse({u["unit_id"] for u in organization["units"]} & {u["unit_id"] for u in user["units"]})
        self.assertEqual(organization, self.build())

    def test_direct_native_observation_source_checkpoint_is_useful(self):
        result = self.build(input_name="source-health.inputs.json")
        self.assertEqual(result["summary"]["dispositions"], {"blocked": 1, "ready_for_review": 2})
        order = [unit["repository"].split("/")[1] for unit in result["units"]]
        self.assertLess(order.index("private"), order.index("shared"))

    def test_wrong_consumer_profile_and_distribution_are_refused(self):
        original = self.inputs()
        for field in ["consumer_id", "profile", "distribution", "state_sha256"]:
            inputs = copy.deepcopy(original)
            inputs[field] = "foreign" if isinstance(inputs[field], str) else {**inputs[field], "sha256": "0" * 64}
            put(self.directory / "inputs.json", inputs)
            self.rejected()

    def test_wrong_catalog_and_native_lock_digests_are_refused(self):
        for name in ["catalog.json", "shared.desired.json", "organization.snapshot.json"]:
            original = (self.directory / name).read_bytes()
            (self.directory / name).write_bytes(original + b" ")
            self.rejected()
            (self.directory / name).write_bytes(original)

    def test_freshly_rehashed_foreign_native_lock_owner_and_producer_are_refused(self):
        original = self.load("shared.desired.json")
        for side in ["repository", "producer"]:
            value = copy.deepcopy(original)
            if side == "repository":
                value["repository"] = "foreign/shared"
            else:
                value["locks"][0]["source"]["owner"] = "foreign/producer"
            self.update("shared.desired.json", value)
            self.rejected()

    def test_outer_and_nested_observatory_represented_commits_must_match(self):
        value = self.load("organization.snapshot.json")
        row = next(row for row in value["repositories"] if row["repository"].endswith("/shared"))
        row["represented_commit"] = "d" * 40
        value["snapshot_id"] = "organization:" + adapter.digest({key: item for key, item in value.items() if key != "snapshot_id"})
        self.update("organization.snapshot.json", value)
        self.rejected()

    def test_outer_observatory_profile_and_health_catalog_mismatch_are_refused(self):
        original = self.load("organization.snapshot.json")
        for key in ["profile", "health_catalog"]:
            value = copy.deepcopy(original)
            value["context"][key]["sha256"] = "f" * 64
            value["snapshot_id"] = "organization:" + adapter.digest({k: v for k, v in value.items() if k != "snapshot_id"})
            self.update("organization.snapshot.json", value)
            self.rejected()

    def test_unknown_native_version_is_refused(self):
        value = self.inputs()
        value["observation"]["contract"] = "unknown/v99"
        put(self.directory / "inputs.json", value)
        self.rejected()

    def test_missing_and_present_private_sources_have_identical_public_failure(self):
        self.rejected(audience="public")
        (self.directory / "shared.desired.json").unlink()
        self.rejected(audience="public")

    def test_no_change_and_paused_native_dispositions_survive(self):
        current = self.load("private.desired.json")
        self.update("private.current.json", current, input_name="source-health.inputs.json")
        manifest = self.load("fleet.manifest.json")
        next(row for row in manifest["repositories"] if row["repository"].endswith("/shared"))["state"] = "paused"
        self.update("fleet.manifest.json", manifest, input_name="source-health.inputs.json")
        result = self.build(input_name="source-health.inputs.json")
        self.assertEqual(result["summary"]["dispositions"], {"blocked": 1, "no_change": 1, "paused": 1})

    def test_output_validator_rejects_resealed_cross_namespace_and_execution_claim(self):
        result = self.build()
        result["context"]["consumer"]["provider"]["login"] = "other-consumer"
        context = adapter.digest(result["context"])
        mapping = {u["unit_id"]: "consumer-upgrade:" + adapter.digest({"scope": context, "native_unit": u["native_unit_id"]}) for u in result["units"]}
        for unit in result["units"]:
            unit["unit_id"] = mapping[unit["unit_id"]]
            unit["context_sha256"] = context
            unit["depends_on"] = [mapping[item] for item in unit["depends_on"]]
        result["plan_digest"] = adapter.digest({k: v for k, v in result.items() if k != "plan_digest"})
        self.assertEqual(adapter.validate_plan(result), ["ORG-OUTPUT-REJECTED"])
        result = self.build()
        result["execution"]["proposal_authorized"] = True
        result["plan_digest"] = adapter.digest({k: v for k, v in result.items() if k != "plan_digest"})
        self.assertTrue(adapter.validate_plan(result))

    def test_owner_source_and_schema_pins_ignore_pyc_and_later_source_swaps(self):
        owner = Path(self.temp.name) / "owner"
        pin = json.loads((ROOT / "contracts/portable-foundation-owner.v1alpha1.lock.json").read_bytes())
        for ref in pin["files"]:
            target = owner / ref["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(OWNER) / ref["path"], target)
        (owner / "tools/__pycache__").mkdir()
        (owner / "tools/__pycache__/portable_foundation.cpython-312.pyc").write_bytes(b"untrusted cache")
        self.assertEqual(adapter.validate_plan(self.build(owner=owner)), [])
        original_read = adapter.read
        last = owner / pin["files"][-1]["path"]
        def swap(path):
            raw = original_read(path)
            if Path(path) == last:
                (owner / "tools/portable_foundation.py").write_text("raise RuntimeError('must not execute')")
                last.write_text("{}")
            return raw
        with patch.object(adapter, "read", side_effect=swap):
            self.assertEqual(adapter.validate_plan(self.build(owner=owner)), [])
        self.rejected(owner=owner)

    def test_cli_outputs_are_0600_exclusive_and_failures_do_not_write(self):
        target = Path(self.temp.name) / "plan.json"
        args = [sys.executable, "-B", str(ROOT / "scripts/plan_organization_convergence.py")]
        for key in ["profile", "distribution", "state", "inputs"]:
            args += ["--" + key, str(self.directory / (key + ".json"))]
        args += ["--hygiene-source", OWNER, "--output", str(target)]
        result = subprocess.run(args, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
        before = target.read_bytes()
        result = subprocess.run(args, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(before, target.read_bytes())
        target.unlink()
        (self.directory / "shared.desired.json").unlink()
        result = subprocess.run(args, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout.strip(), '{"valid": false, "diagnostics": ["ORG-INPUT-REJECTED"]}')
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
