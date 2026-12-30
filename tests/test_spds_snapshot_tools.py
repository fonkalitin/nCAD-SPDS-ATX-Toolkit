# -*- coding: utf-8 -*-
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPDS_DB = ROOT / "tools" / "spds_db"
if str(SPDS_DB) not in sys.path:
    sys.path.insert(0, str(SPDS_DB))
import snapshot_restore as sr  # noqa: E402


def sample_snapshot():
    return {
        "format": "spds-db-element-snapshot-v1",
        "element": {
            "Counter": 123, "Folder": 1063, "MCSUID": 5867240038996249724, "PartType": 32768,
            "ObjectClass": 648, "UserID": 2, "Time": "2026-01-15T10:00:00+06:00",
            "Preview": "\\x0a0b", "TargetElement": 0,
        },
        "documents": [
            {"Counter": 1, "Element": 123, "NameRID": 1, "Type": 0, "ViewType": 0, "ModelID": 0,
             "SystemName": "Header", "GUID": "11111111-2222-3333-4444-555555555555",
             "Time": "2026-01-15T10:00:00+06:00", "Text": "it's $snap$ text", "DataBase64": "AQID", "Preview": None},
            {"Counter": 2, "Element": 123, "NameRID": 2, "Type": 0, "ViewType": 131072, "ModelID": 0,
             "SystemName": "impl", "GUID": "11111111-2222-3333-4444-555555555556",
             "Time": "2026-01-15T10:00:00+06:00", "Text": None, "DataHex": "0a0b0c", "Preview": "\\xff"},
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


class SnapshotRestoreSqlTest(unittest.TestCase):
    def test_sql_string_quoting(self):
        self.assertEqual(sr.sql_str(None), "NULL")
        self.assertEqual(sr.sql_str("a'b"), "'a''b'")
        self.assertEqual(sr.sql_str("Cyrillic текст"), "'Cyrillic текст'")

    def test_sql_string_escapes_crlf_and_backslashes(self):
        # RTF-ресурсы: обратные слэши и CRLF не должны искажаться при передаче в psql
        self.assertEqual(sr.sql_str("a\r\nb\\c"), "E'a\\r\\nb\\\\c'")
        self.assertEqual(sr.sql_str("it's\r\n"), "E'it''s\\r\\n'")
        self.assertEqual(sr.sql_str("tab\there"), "E'tab\\there'")

    def test_bytea_hex_literal(self):
        self.assertEqual(sr.sql_bytea_hex(None), "NULL::bytea")
        self.assertEqual(sr.sql_bytea_hex(""), "''::bytea")
        self.assertEqual(sr.sql_bytea_hex("\\x0a0b"), "decode('0a0b', 'hex')")
        with self.assertRaises(ValueError):
            sr.sql_bytea_hex("zz")

    def test_data_literal_supports_base64_and_hex(self):
        self.assertEqual(sr.sql_data_literal({"DataBase64": "AQID"}), "decode('AQID', 'base64')")
        self.assertEqual(sr.sql_data_literal({"DataHex": "0A 0B"}), "decode('0a0b', 'hex')")
        self.assertEqual(sr.sql_data_literal({"DataHex": "0a0b0c"}), "decode('0a0b0c', 'hex')")
        self.assertEqual(sr.sql_data_literal({"DataBase64": None}), "NULL::bytea")
        self.assertEqual(sr.sql_data_literal({}), "NULL::bytea")

    def test_build_restore_sql_transaction_and_entities(self):
        sql = sr.build_restore_sql(sample_snapshot(), folder_counter=42)
        self.assertTrue(sql.startswith("BEGIN;\n"))
        self.assertTrue(sql.rstrip().endswith("COMMIT;"))
        self.assertIn('INSERT INTO "Elements"', sql)
        self.assertIn('INSERT INTO "Documents"', sql)
        self.assertIn('INSERT INTO "Resources"', sql)
        self.assertIn("RETURNING \"Counter\" INTO v_elem", sql)
        self.assertIn("5867240038996249724", sql)
        self.assertIn("42, 5867240038996249724", sql)
        self.assertIn("'it''s $snap$ text'", sql)
        self.assertIn("decode('AQID', 'base64')", sql)
        self.assertIn("decode('0a0b0c', 'hex')", sql)
        self.assertIn("decode('0a0b', 'hex')", sql)
        self.assertIn("'Длина кабеля'", sql)
        # тег dollar-quote не должен конфликтовать с '$snap$' в тексте
        self.assertNotIn("DO $snap$\n", sql)
        self.assertIn("DO $snap1$\n", sql)

    def test_new_mcsuid_overrides_identity(self):
        sql = sr.build_restore_sql(sample_snapshot(), folder_counter=7, new_mcsuid=999)
        self.assertIn("7, 999, 32768, 648", sql)
        self.assertIn("restored MCSUID 999", sql)

    def test_sql_double_literal(self):
        self.assertEqual(sr.sql_double(None), "0.0")
        self.assertEqual(sr.sql_double(0), "0.0")
        self.assertEqual(sr.sql_double(2.5), "2.5")
        with self.assertRaises(ValueError):
            sr.sql_double("nan")

    def test_build_restore_sql_tables_remap_ids(self):
        sql = sr.build_restore_sql(sample_snapshot(), folder_counter=42)
        self.assertIn('INSERT INTO "Tables"', sql)
        self.assertIn('INSERT INTO "TableColumns"', sql)
        self.assertIn('INSERT INTO "TableRows"', sql)
        self.assertIn('INSERT INTO "TableValues"', sql)
        self.assertIn('RETURNING "Counter" INTO v_tbl_0;', sql)
        self.assertIn('RETURNING "Counter" INTO v_tcol_0_0;', sql)
        self.assertIn('RETURNING "Counter" INTO v_tcol_0_1;', sql)
        self.assertIn('RETURNING "Counter" INTO v_trow_0_0;', sql)
        self.assertIn('RETURNING "Counter" INTO v_trow_0_1;', sql)
        # старые Counter колонок/строк (600/601, 700/702) заменены на переменные
        self.assertIn('VALUES (v_tbl_0, 0, 94, \'matType3\')', sql)
        self.assertIn('VALUES (v_tbl_0, 5) RETURNING "Counter" INTO v_trow_0_1;', sql)
        self.assertIn('VALUES (v_tcol_0_0, v_trow_0_0, 0.0, \'Наконечник\');', sql)
        self.assertIn('VALUES (v_tcol_0_1, v_trow_0_1, 2.5, \'a\'\'b\');', sql)
        # старых идентификаторов в TableValues быть не должно
        self.assertNotIn("VALUES (600, 700", sql)
        self.assertNotIn("VALUES (601, 702", sql)

    def test_snapshot_without_tables_supported(self):
        snap = sample_snapshot()
        snap.pop("tables")
        sql = sr.build_restore_sql(snap, folder_counter=42)
        self.assertNotIn('INSERT INTO "Tables"', sql)
        self.assertEqual(sr.count_snapshot(snap)["tables"], 0)

    def test_table_value_with_unknown_row_rejected(self):
        snap = sample_snapshot()
        snap["tables"][0]["values"][0]["RowID"] = 99999
        with self.assertRaises(ValueError):
            sr.build_restore_sql(snap, folder_counter=42)

    def test_count_snapshot(self):
        c = sr.count_snapshot(sample_snapshot())
        self.assertEqual(c, {"documents": 2, "resources": 1, "tables": 1, "tableColumns": 2,
                             "tableRows": 2, "tableValues": 2})


if __name__ == "__main__":
    unittest.main()
