"""Unit tests use small deterministic fixtures; no live database or Office required."""
import datetime as dt
import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from decimal import Decimal
from src.reporting.excel_report import audit_records, generate, metric_totals, validate_contract

def sample_data():
    month=[]
    for y in (2023,2024,2025):
        for m in range(1,13):
            month.append(dict(YearMonthKey=y*100+m,Year=y,Month=dt.date(y,m,1),
                 RevenueLKR=1000,COGSLKR=400,GrossProfitLKR=600,FreightCostLKR=50,
                 OperatingExpenseLKR=25,ProductionLossLKR=5,OperatingProfitLKR=520,
                 PlannedMinutes=100,ProductiveIdealMinutes=60,SalesOrders=10,
                 OTIFEligibleOrders=8,OTIFPassedOrders=4,OverdueUnits=20))
    return {
        "Monthly":month,
        "Suppliers":[dict(SupplierID="SUP001",SupplierName="Fixture supplier",ProcurementValueLKR=12000,
                          CompletedDeliveries=10,OnTimeDeliveries=8,OnTimeRate=Decimal(".8"),AvgLeadDays=3)],
        "Replenishment":[dict(PolicyID="POL001",WarehouseName="Fixture",MaterialID="MAT001",MaterialName="Fabric",
                               UnitOfMeasure="m",PreferredSupplierName="Fixture supplier",StockQuantity=100,
                               OpenPurchaseQuantity=0,InventoryPositionQuantity=100,ReorderPoint=125,TargetStock=200,
                               RecommendedOrderQuantity=100,ReplenishmentStatus="Reorder")],
        "Stock":[dict(SnapshotDate=dt.date(2025,12,31),WarehouseName="Fixture",ItemType="MATERIAL",ItemID="MAT001",
                      ItemName="Fabric",UnitOfMeasure="m",StockQuantity=100,InventoryValueLKR=500,IsZeroStock=0)],
        "Controls":[dict(RevenueLKR=36000,GrossProfitLKR=21600,OperatingProfitLKR=18720,OEE=Decimal(".60"),
                         OTIF=Decimal(".50"),SalesOrders=360,OverdueUnits=720,ProcurementValueLKR=12000,
                         InventoryValueLKR=500,InventoryPositions=1,ReplenishmentPolicies=1,ReorderPositions=1,MonthlyRecords=36)]
    }

class TestExcelReport(unittest.TestCase):
    def test_audit_passes_13(self):
        checks=audit_records(sample_data())
        self.assertEqual(len(checks),13)
        self.assertTrue(all(c["status"]=="PASS" for c in checks))
    def test_financial_totals_and_ratios(self):
        m=metric_totals(sample_data()["Monthly"])
        self.assertEqual(m["RevenueLKR"],36000)
        self.assertEqual(m["OperatingProfitLKR"],18720)
        self.assertEqual(m["OEE"],Decimal(".6"))
        self.assertEqual(m["OTIF"],Decimal(".5"))
    def test_weighted_not_average(self):
        data=sample_data()["Monthly"][:2]
        data[1]["PlannedMinutes"]=300
        data[1]["ProductiveIdealMinutes"]=90
        self.assertEqual(metric_totals(data)["OEE"],Decimal(".375"))
    def test_zero_denominator(self):
        rows=sample_data()["Monthly"]
        for r in rows:r["PlannedMinutes"]=0;r["ProductiveIdealMinutes"]=0
        self.assertIsNone(metric_totals(rows)["OEE"])
    def test_missing_month(self):
        d=sample_data();d["Monthly"].pop()
        with self.assertRaises(ValueError):validate_contract(d)
    def test_duplicate_policy(self):
        d=sample_data();d["Replenishment"].append(d["Replenishment"][0].copy())
        with self.assertRaises(ValueError):validate_contract(d)
    def test_failed_control_blocks_output(self):
        d=sample_data();d["Controls"][0]["RevenueLKR"]+=1
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.xlsx"
            with self.assertRaises(RuntimeError):generate(p,d)
            self.assertFalse(p.exists())
    def test_generated_native_excel_features(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"report.xlsx"
            paths=generate(p,sample_data())
            self.assertTrue(all(f.exists() for f in paths))
            with zipfile.ZipFile(p) as z:
                self.assertIsNone(z.testzip())
                self.assertIn("xl/charts/chart1.xml",z.namelist())
                self.assertEqual(sum(n.startswith("xl/tables/table") and n.endswith(".xml") for n in z.namelist()),5)
                ns={"x":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
                root=ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
                self.assertIsNotNone(root.find("x:dataValidations",ns))
                formula=root.find(".//x:c[@r='C11']/x:f",ns).text
                self.assertIn("ProductiveIdealMinutes",formula)
                self.assertIn("SUMIFS",formula)
                value=root.find(".//x:c[@r='C11']/x:v",ns).text
                self.assertAlmostEqual(float(value),0.6)
                fx=root.find(".//x:c[@r='C24']/x:f",ns).text
                self.assertIn("XLOOKUP",fx)
            with self.assertRaises(FileExistsError):generate(p,sample_data())

if __name__=="__main__":
    unittest.main()
