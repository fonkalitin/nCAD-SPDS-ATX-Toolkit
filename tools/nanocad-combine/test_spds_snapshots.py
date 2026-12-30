import json
import tempfile
import unittest
from pathlib import Path

import spds_snapshots


def sample_snapshot():
    return {
        "format": "spds-db-element-snapshot-v1",
        "source": "pgsql:localhost:nspds240",
        "exportedAt": "2026-01-15T10:00:00+06:00",
        "element": {
            "Counter": 123, "Folder": 1063, "MCSUID": 5867240038996249724, "PartType": 32768,
            "ObjectClass": 648, "UserID": 2, "Time": "2026-01-15T10:00:00+06:00",
            "Preview": "\\x0a0b", "TargetElement": 0,
        },
        "documents": [
            {"Counter": 1, "Element": 123, "NameRID": 1, "Type": 0, "ViewType": 0, "ModelID": 0,
             "SystemName": "Marker", "GUID": "11111111-2222-3333-4444-555555555555",
             "Time": "2026-01-15T10:00:00+06:00", "Text": "it's text", "DataBase64": "AQID", "Preview": None},
            {"Counter": 2, "Element": 123, "NameRID": 2, "Type": 0, "ViewType": 131072, "ModelID": 0,
             "SystemName": "impl", "GUID": "11111111-2222-3333-4444-555555555556",
             "Time": "2026-01-15T10:00:00+06:00", "Text": None, "DataHex": "0a 0b 0c", "Preview": "\\xff"},
        ],
        "resources": [
            {"Counter": 9, "Element": 123, "ElementRID": 1, "Identificator": None, "Russian": "Длина кабеля",
             "English": None, "German": None, "Polish": None, "Czech": None, "French": None,
             "Chinese": None, "Spanish": None, "Korean": None},
        ],
        "tables": [
            {
                "table": {"Counter": 500, "TableID": 0, "Type": 0, "Time": "2026-01-15T10:00:00+06:00",
                          "SystemName": "Table0", "ReferenceUID": 0, "ReferenceID": 0},
                "columns": [
                    {"Counter": 600, "Type": 0, "NameRID": 94, "SystemName": "matType3"},
                    {"Counter": 601, "Type": 0, "NameRID": 95, "SystemName": "matType4"},
                ],
                "rows": [{"Counter": 700, "Row": 1}, {"Counter": 702, "Row": 5}],
                "values": [
                    {"Counter": 800, "ColumnID": 600, "RowID": 700, "Double": 0, "String": "Наконечник"},
                    {"Counter": 801, "ColumnID": 601, "RowID": 702, "Double": 2.5, "String": "a'b"},
                ],
            }
        ],
        "counts": {"documents": 2, "resources": 1, "tables": 1, "tableColumns": 2,
                   "tableRows": 2, "tableValues": 2},
    }


class FakeProc:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class SpdsSnapshotsTests(unittest.TestCase):
    def test_tool_catalog(self):
        names = {tool["name"] for tool in spds_snapshots.TOOLS}
        self.assertEqual(names, {
            "snapshot.catalog", "snapshot.inspect", "snapshot.validate",
            "snapshot.export", "snapshot.restore",
        })
        for tool in spds_snapshots.TOOLS:
            self.assertEqual(tool["inputSchema"]["type"], "object")
        self.assertEqual(spds_snapshots.WRITE_TOOLS, {"snapshot.restore"})

    def test_catalog_with_custom_index_and_role_filter(self):
        with tempfile.TemporaryDirectory() as temp:
            index = Path(temp) / "index.json"
            index.write_text(json.dumps({
                "format": "svp-spds-db-template-map-v1",
                "counts": {"objects": 2, "bytes": 10},
                "role_groups": {"core": "ядро"},
                "objects": [
                    {"mcsuid": "1", "name": "A", "role_group": "core", "file": "objects/a.json"},
                    {"mcsuid": "2", "name": "B", "role_group": "alternative_rejected"},
                ],
            }, ensure_ascii=False), encoding="utf-8")
            data = spds_snapshots.call_tool("snapshot.catalog", {"path": str(index)})[0]
            self.assertTrue(data["ok"])
            self.assertEqual(data["objectCount"], 2)
            self.assertTrue(data["objects"][0]["snapshotPath"].endswith("objects\\a.json") or
                            data["objects"][0]["snapshotPath"].endswith("objects/a.json"))
            core = spds_snapshots.catalog(str(index), role_group="core")
            self.assertEqual(core["objectCount"], 1)
            self.assertEqual(core["objects"][0]["mcsuid"], "1")
            self.assertNotIn("objects", spds_snapshots.catalog(str(index), include_objects=False))

    def test_validate_valid_and_tables(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "one.database.json"
            path.write_text(json.dumps(sample_snapshot(), ensure_ascii=False), encoding="utf-8")
            result = spds_snapshots.call_tool("snapshot.validate", {"path": str(path)})[0]
            self.assertTrue(result["ok"])
            self.assertEqual(result["totals"]["valid"], 1)
            self.assertEqual(result["totals"]["tables"], 1)
            self.assertEqual(result["totals"]["tableValues"], 2)
            self.assertEqual(result["files"][0]["errors"], [])
            self.assertEqual(result["files"][0]["name"], "Длина кабеля")

    def test_validate_old_snapshot_without_tables(self):
        with tempfile.TemporaryDirectory() as temp:
            snap = sample_snapshot()
            snap.pop("tables")
            snap["counts"] = {"documents": 2, "resources": 1}
            path = Path(temp) / "old.database.json"
            path.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
            result = spds_snapshots.validate_snapshots(str(Path(temp)))
            self.assertTrue(result["ok"], result)
            self.assertTrue(any("tables" in w for w in result["files"][0]["warnings"]))

    def test_validate_detects_broken_counts_refs_and_data(self):
        with tempfile.TemporaryDirectory() as temp:
            snap = sample_snapshot()
            snap["counts"]["tableValues"] = 99
            snap["tables"][0]["values"][0]["RowID"] = 99999
            snap["documents"][0]["DataHex"] = "zz"
            snap["tables"][0]["values"][1]["Double"] = "NaN"
            path = Path(temp) / "bad.database.json"
            path.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
            result = spds_snapshots.validate_snapshots(str(path))
            self.assertFalse(result["ok"])
            errors = "\n".join(result["files"][0]["errors"])
            self.assertIn("counts.tableValues", errors)
            self.assertIn("RowID", errors)
            self.assertIn("некорректный DataHex", errors)
            self.assertIn("Double", errors)

    def test_inspect_summary_and_sections(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "one.database.json"
            path.write_text(json.dumps(sample_snapshot(), ensure_ascii=False), encoding="utf-8")
            result = spds_snapshots.call_tool("snapshot.inspect", {"path": str(path)})[0]
            self.assertTrue(result["ok"])
            entry = result["files"][0]
            self.assertEqual(entry["element"]["MCSUID"], 5867240038996249724)
            self.assertEqual(entry["name"], "Длина кабеля")
            self.assertEqual(entry["counts"]["tableRows"], 2)
            self.assertEqual(entry["documents"][0]["dataEncoding"], "DataBase64")
            self.assertEqual(entry["documents"][1]["dataEncoding"], "DataHex")
            self.assertEqual(entry["tables"][0]["table"]["SystemName"], "Table0")
            self.assertEqual(entry["tables"][0]["rowNumbers"], [1, 5])
            self.assertNotIn("resources", entry)
            full = spds_snapshots.inspect_snapshots(str(path), sections=["resources", "tables"])
            self.assertEqual(len(full["files"][0]["resources"]), 1)
            self.assertEqual(full["files"][0]["tables"][0]["values"][1]["String"], "a'b")

    def test_inspect_mcsuid_filter(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "one.database.json"
            path.write_text(json.dumps(sample_snapshot(), ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(ValueError):
                spds_snapshots.inspect_snapshots(str(path), mcsuid=1)
            found = spds_snapshots.inspect_snapshots(str(path), mcsuid=5867240038996249724)
            self.assertEqual(len(found["files"]), 1)

    def test_export_builds_command_and_parses_result(self):
        calls = []

        def fake_run(script, argv, password=None):
            calls.append((script, argv, password))
            return FakeProc(stdout=json.dumps({
                "output": "/tmp/out.json", "mcsuid": 5867240038996249724, "counter": 1,
                "documents": 2, "resources": 1, "tables": 1, "tableColumns": 2,
                "tableRows": 2, "tableValues": 2, "bytes": 100,
            }) + "\n")

        original = spds_snapshots._run_cli
        spds_snapshots._run_cli = fake_run
        try:
            result, wrote = spds_snapshots.call_tool("snapshot.export", {
                "mcsuid": 5867240038996249724, "output": "runtime/exports/mark.json",
                "dataEncoding": "hex", "password": "secret",
            })
        finally:
            spds_snapshots._run_cli = original
        self.assertFalse(wrote)
        self.assertTrue(result["ok"])
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["exported"][0]["tables"], 1)
        script, argv, password = calls[0]
        self.assertEqual(script, spds_snapshots.EXPORT_SCRIPT)
        self.assertIn("5867240038996249724", argv)
        self.assertIn("--output", argv)
        self.assertIn("hex", argv)
        self.assertTrue(any(str(a).endswith("mark.json") for a in argv))
        self.assertEqual(password, "secret")
        self.assertFalse(any("secret" in str(a) for a in argv))

    def test_export_requires_target(self):
        with self.assertRaisesRegex(ValueError, "mcsuid"):
            spds_snapshots.export_snapshots({})
        with self.assertRaisesRegex(ValueError, "outDir"):
            spds_snapshots.export_snapshots({"mcsuids": [1, 2]})

    def test_restore_requires_confirm_and_database(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "one.database.json"
            path.write_text(json.dumps(sample_snapshot(), ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "confirm=true"):
                spds_snapshots.call_tool("snapshot.restore", {"path": str(path), "database": "test_db"})
            with self.assertRaisesRegex(ValueError, "database"):
                spds_snapshots.call_tool("snapshot.restore", {"path": str(path), "database": ""})
            with self.assertRaisesRegex(ValueError, "path"):
                spds_snapshots.call_tool("snapshot.restore", {"database": "test_db", "confirm": True})

    def test_restore_dry_run_and_write_command(self):
        calls = []

        def fake_run(script, argv, password=None):
            calls.append((script, argv, password))
            return FakeProc(stdout=(
                "  папка one.database.json: путь ['Схемы внешних проводок']\n"
                "  dry-run: будет создана папка 'Схемы внешних проводок'\n"
                "[dry-run] one.database.json: MCSUID 5867240038996249724 -> папка None, docs=2, resources=1, tables=1, values=2\n"
                + json.dumps({"restored": "one.database.json", "mcsuid": 5867240038996249724,
                              "counter": 5, "name": "Длина кабеля", "folder": 1,
                              "documents": 2, "resources": 1, "tables": 1, "tableColumns": 2,
                              "tableRows": 2, "tableValues": 2, "verified": True}, ensure_ascii=False) + "\n"
            ))

        original = spds_snapshots._run_cli
        spds_snapshots._run_cli = fake_run
        try:
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "one.database.json"
                path.write_text(json.dumps(sample_snapshot(), ensure_ascii=False), encoding="utf-8")
                dry, wrote = spds_snapshots.call_tool("snapshot.restore", {
                    "path": str(path), "database": "test_db", "dryRun": True,
                })
                self.assertFalse(wrote)
                self.assertTrue(dry["dryRun"])
                self.assertEqual(dry["count"], 1)
                self.assertIn("--dry-run", calls[-1][1])
                live, wrote = spds_snapshots.call_tool("snapshot.restore", {
                    "path": str(path), "database": "test_db", "confirm": True,
                    "newMcsuid": 8900000000000000001, "folder": 3, "onExists": "skip",
                    "password": "secret",
                })
                self.assertTrue(wrote)
                self.assertTrue(live["ok"])
                self.assertEqual(live["results"][0]["tables"], 1)
                argv = calls[-1][1]
                self.assertIn("--new-mcsuid", argv)
                self.assertIn("8900000000000000001", argv)
                self.assertIn("--folder", argv)
                self.assertIn("skip", argv)
                self.assertNotIn("--dry-run", argv)
                self.assertFalse(any("secret" in str(a) for a in argv))
        finally:
            spds_snapshots._run_cli = original

    def test_restore_error_from_cli(self):
        original = spds_snapshots._run_cli
        spds_snapshots._run_cli = lambda script, argv, password=None: FakeProc(
            returncode=1, stderr="psql failed")
        try:
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "one.database.json"
                path.write_text(json.dumps(sample_snapshot()), encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "psql failed"):
                    spds_snapshots.restore_snapshots({
                        "path": str(path), "database": "test_db", "confirm": True,
                    })
        finally:
            spds_snapshots._run_cli = original


if __name__ == "__main__":
    unittest.main()
