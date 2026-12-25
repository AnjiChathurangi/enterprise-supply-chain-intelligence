import csv
import io
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from src.reporting.phase12_reports import NS,FIELDS,COLUMNS,csv_text,generate,rdl_bytes,validate

# Reuse Phase 11 deterministic fixture; no SQL Server or Office dependency.
from .test_excel_report import sample_data

class TestPhase12Reports(unittest.TestCase):
    def test_8_reconciliations(self):
        d=sample_data()
        self.assertEqual(len(validate(d["Monthly"],d["Controls"])),8)

    def test_public_extract_is_whitelisted(self):
        d=sample_data();d["Monthly"][0]["CustomerName"]="not for export"
        lines=list(csv.DictReader(io.StringIO(csv_text(d["Monthly"]))))
        self.assertEqual(len(lines),36)
        self.assertEqual(tuple(lines[0]),FIELDS)
        self.assertNotIn("CustomerName",lines[0])

    def test_invalid_controls_block_export(self):
        d=sample_data();d["Controls"][0]["RevenueLKR"]+=1
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):generate(tmp,d["Monthly"],d["Controls"])
            self.assertEqual(list(Path(tmp).rglob("*.csv")),[])
    def test_rdl_query_and_parameter(self):
        root=ET.fromstring(rdl_bytes())
        n={"r":NS}
        param=root.find(".//r:ReportParameter[@Name='ReportingYear']",n)
        self.assertIsNotNone(param)
        q=root.find(".//r:CommandText",n).text
        self.assertIn("@ReportingYear",q)
        self.assertIn("reporting.vw_MonthlyFinancials",q)
        self.assertEqual([x.attrib["Name"] for x in root.findall(".//r:Field",n)],list(FIELDS))
        self.assertEqual(len(root.findall(".//r:TablixColumn",n)),len(COLUMNS))
        for row in root.findall(".//r:TablixRow",n):
            self.assertEqual(len(row.findall(".//r:TablixCell",n)),len(COLUMNS))
        t={x.attrib["Name"]:x for x in root.findall(".//r:Textbox",n)}
        self.assertIn('Sum(Fields!ProductiveIdealMinutes.Value',t["TotalOEE"].find(".//r:Value",n).text)
    def test_write_outputs_and_prevent_overwrite(self):
        d=sample_data()
        with tempfile.TemporaryDirectory() as tmp:
            a,b=generate(tmp,d["Monthly"],d["Controls"])
            self.assertTrue(a.exists() and b.exists())
            with a.open(encoding="utf-8-sig") as f:
                self.assertEqual(len(list(csv.DictReader(f))),36)
            self.assertEqual(ET.parse(b).getroot().tag,f"{{{NS}}}Report")
            with self.assertRaises(FileExistsError):generate(tmp,d["Monthly"],d["Controls"])
