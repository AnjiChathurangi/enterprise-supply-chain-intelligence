"""Step 7.9: reporting views, grain and numerical integration tests.

All fixture changes are made in one uncommitted IM_DW transaction.
Never run this module in parallel against a shared warehouse.
"""

from decimal import Decimal
from uuid import uuid4

import pytest

from src.database.connection import get_connection


VIEWS = [
    "vw_ReportingContext",
    "vw_ProcurementMonthly",
    "vw_PurchaseOrderFulfillment",
    "vw_GoodsReceiptMonthly",
    "vw_InboundDeliveryMonthly",
    "vw_InventoryMovementMonthly",
    "vw_InventoryPosition",
    "vw_InventoryReplenishment",
    "vw_ProductionPlanMonthly",
    "vw_ProductionMonthly",
    "vw_ProductionOEEMonthly",
    "vw_MaterialConsumptionMonthly",
    "vw_QualityMonthly",
    "vw_DefectPareto",
    "vw_SalesMonthly",
    "vw_OrderFulfillment",
    "vw_ProductDemandMonthly",
    "vw_ShipmentMonthly",
    "vw_BudgetVariance",
    "vw_MonthlyFinancials",
    "vw_ExecutiveKPIs",
]

GRAINS = {
    "vw_ProcurementMonthly": "YearMonthKey, SupplierKey, FactoryKey",
    "vw_PurchaseOrderFulfillment": "PurchaseOrderItemID",
    "vw_GoodsReceiptMonthly": "YearMonthKey, SupplierKey, MaterialKey, WarehouseKey, UnitOfMeasure",
    "vw_InboundDeliveryMonthly": "YearMonthKey, SupplierKey, FactoryKey",
    "vw_InventoryMovementMonthly": "YearMonthKey, WarehouseKey, ItemKey, UnitOfMeasure",
    "vw_InventoryPosition": "WarehouseID, ItemType, ItemID",
    "vw_InventoryReplenishment": "WarehouseID, MaterialID",
    "vw_ProductionPlanMonthly": "YearMonthKey, FactoryKey, ProductionLineKey, ProductKey",
    "vw_ProductionMonthly": "YearMonthKey, FactoryKey, ProductionLineKey, ProductKey",
    "vw_ProductionOEEMonthly": "YearMonthKey, FactoryKey, ProductionLineKey, ProductKey",
    "vw_MaterialConsumptionMonthly": "YearMonthKey, FactoryKey, MaterialKey, UnitOfMeasure",
    "vw_QualityMonthly": "YearMonthKey, FactoryKey, InspectionTypeKey, UnitOfMeasure",
    "vw_DefectPareto": "InspectionTypeKey, UnitOfMeasure, DefectCategoryKey",
    "vw_SalesMonthly": "YearMonthKey, CustomerKey, ProductKey, FactoryKey",
    "vw_OrderFulfillment": "SalesOrderID",
    "vw_ProductDemandMonthly": "YearMonthKey, ProductKey",
    "vw_ShipmentMonthly": "YearMonthKey, TransportModeKey, DestinationGeographyKey",
    "vw_BudgetVariance": "BudgetID",
    "vw_MonthlyFinancials": "YearMonthKey",
}

CUT = 20251231
DUE = 20251230
DISPATCH = 20251229
FUTURE = 20260101
MONTH = 202512


def rows(connection, sql, params=()):
    cursor = connection.cursor()
    try:
        cursor.execute(sql, tuple(params))
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    finally:
        cursor.close()


def one(connection, sql, params=()):
    result = rows(connection, sql, params)
    assert len(result) == 1, result
    return result[0]


def insert(connection, table, key=None, **values):
    """Insert fixed, trusted fixture identifiers; parameterize every value."""
    cols = ", ".join(f"[{name}]" for name in values)
    placeholders = ", ".join("?" for _ in values)
    output = f" OUTPUT INSERTED.[{key}]" if key else ""
    sql = f"INSERT INTO {table} ({cols}){output} VALUES ({placeholders});"
    cursor = connection.cursor()
    try:
        cursor.execute(sql, tuple(values.values()))
        return cursor.fetchone()[0] if key else None
    finally:
        cursor.close()


def close_to(actual, expected, tolerance="0.0001"):
    assert actual is not None
    assert abs(Decimal(str(actual)) - Decimal(str(expected))) <= Decimal(tolerance)


@pytest.fixture(scope="module")
def fixture_data():
    connection = get_connection(database="IM_DW", autocommit=False)
    prefix = "T79" + uuid4().hex[:10]
    batch_name = f"Reporting integration {prefix}"
    try:
        cursor = connection.cursor()
        try:
            cursor.execute("""
                SET NOCOUNT ON;
                SET QUOTED_IDENTIFIER ON;
                SET ANSI_NULLS ON;
                SET ANSI_PADDING ON;
                SET ANSI_WARNINGS ON;
                SET CONCAT_NULL_YIELDS_NULL ON;
                SET ARITHABORT ON;
                SET NUMERIC_ROUNDABORT OFF;
            """)
        finally:
            cursor.close()

        context = one(connection, "SELECT * FROM reporting.vw_ReportingContext")
        assert context["AsOfDateKey"] == CUT
        before = one(connection, "SELECT * FROM reporting.vw_ExecutiveKPIs")
        before_month = rows(connection,
                            "SELECT * FROM reporting.vw_MonthlyFinancials WHERE YearMonthKey=?",
                            (MONTH,))
        batch = insert(connection, "etl.BatchExecution", "BatchID",
                       BatchName=batch_name, LoadType="FULL")

        def id_(suffix):
            return prefix + suffix

        def dim(table, key, **values):
            return insert(connection, f"dim.{table}", key, **values)

        def fact(table, **values):
            insert(connection, f"fact.{table}", BatchID=batch, **values)

        def scd(start="2023-01-01T00:00:00", end="9999-12-31T23:59:59.999", current=1, version=1):
            return dict(EffectiveFrom=start, EffectiveTo=end, IsCurrent=current,
                        VersionNumber=version, BatchID=batch)

        factory = dim("Factory", "FactoryKey", FactoryID=id_("F"),
                      FactoryName=id_("Factory"), Location="Test", Country="Sri Lanka",
                      NumberOfLines=1, OperatingStatus="Active", BatchID=batch)
        wh = dim("Warehouse", "WarehouseKey", WarehouseID=id_("W"),
                 WarehouseName=id_("Warehouse"), WarehouseType="Raw Materials",
                 FactoryID=id_("F"), FactoryName=id_("Factory"), FactoryLocation="Test",
                 StorageCapacityM3=100, OperatingStatus="Active", BatchID=batch)
        line = dim("ProductionLine", "ProductionLineKey", LineID=id_("L"),
                   LineName=id_("Line"), FactoryID=id_("F"), FactoryName=id_("Factory"),
                   WorkersPerShift=10, ShiftsPerDay=1, ShiftDurationMinutes=480,
                   TargetEfficiency=Decimal("0.8"), BaselineDowntimeRate=Decimal("0.1"),
                   OperatingStatus="Active", BatchID=batch)

        supplier_common = dict(SupplierID=id_("S"), Country="Sri Lanka",
                               SupplierType="Domestic", CurrencyCode="LKR",
                               StandardLeadTimeDays=3, PaymentTermsDays=30,
                               DeliveryReliability=Decimal("0.9"),
                               BaselineRejectionRate=Decimal("0.02"), SupplierStatus="Active")
        old_supplier = dim("Supplier", "SupplierKey", **supplier_common,
                           SupplierName=id_("OldSupplier"), SupplierRating="B",
                           **scd(end="2025-12-30T00:00:00", current=0))
        supplier = dim("Supplier", "SupplierKey", **supplier_common,
                       SupplierName=id_("NewSupplier"), SupplierRating="A",
                       **scd(start="2025-12-30T00:00:00", version=2))
        customer = dim("Customer", "CustomerKey", CustomerID=id_("C"),
                       CustomerName=id_("Customer"), Country="Sri Lanka",
                       MarketType="Domestic", CustomerSegment="Standard", CurrencyCode="LKR",
                       PaymentTermsDays=30, DemandWeight=1, CustomerStatus="Active", **scd())
        product = dim("Product", "ProductKey", ProductID=id_("P"), SKU=id_("SKU"),
                      ProductName=id_("Product"), ProductCategory="Test Category",
                      UnitOfMeasure="PCS", StandardUnitCostLKR=6, ProductStatus="Active",
                      **scd())
        material = dim("Material", "MaterialKey", MaterialID=id_("M"),
                       MaterialCode=id_("MC"), MaterialName=id_("Material"),
                       MaterialCategory="Fabric", UnitOfMeasure="M",
                       StandardUnitCostLKR=10, MinimumOrderQuantity=50,
                       StandardLeadTimeDays=3, MaterialStatus="Active", **scd())
        missing_material = dim("Material", "MaterialKey", MaterialID=id_("MX"),
                               MaterialCode=id_("MXC"), MaterialName=id_("MissingMaterial"),
                               MaterialCategory="Fabric", UnitOfMeasure="M",
                               MaterialStatus="Active", **scd())
        item = dim("Item", "ItemKey", ItemType="MATERIAL", ItemID=id_("M"),
                   ItemCode=id_("MC"), ItemName=id_("Material"), ItemCategory="Fabric",
                   UnitOfMeasure="M", StandardUnitCostLKR=10, ItemStatus="Active", **scd())
        product_item = dim("Item", "ItemKey", ItemType="PRODUCT", ItemID=id_("P"),
                           ItemCode=id_("SKU"), ItemName=id_("Product"),
                           ItemCategory="Test Category", UnitOfMeasure="PCS",
                           StandardUnitCostLKR=6, ItemStatus="Active", **scd())
        transport = dim("TransportMode", "TransportModeKey", TransportModeName=id_("Road"))
        geography = dim("Geography", "GeographyKey", CountryName=id_("Destination"))
        movement = dim("MovementType", "MovementTypeKey", MovementTypeCode=id_("IN"), Direction="IN")
        movement_out = dim("MovementType", "MovementTypeKey", MovementTypeCode=id_("OUT"), Direction="OUT")
        inspection = dim("InspectionType", "InspectionTypeKey", InspectionTypeName=id_("Inspection"))
        defect_a = dim("DefectCategory", "DefectCategoryKey", DefectCategoryName=id_("DefectA"))
        defect_b = dim("DefectCategory", "DefectCategoryKey", DefectCategoryName=id_("DefectB"))
        department = dim("Department", "DepartmentKey", DepartmentName=id_("Dept"))
        expense_category = dim("ExpenseCategory", "ExpenseCategoryKey", ExpenseCategoryName=id_("Expense"))

        # PO line balances: ordered = received + outstanding, not accepted + outstanding.
        po_id = id_("PO")
        po_base = dict(OrderDateKey=DISPATCH, ExpectedDeliveryDateKey=DUE, SupplierKey=old_supplier,
                       MaterialKey=material, WarehouseKey=wh, FactoryKey=factory, CurrencyKey=-1,
                       PurchaseOrderID=po_id, PurchaseRequisitionID=id_("PR"),
                       UnitPrice=10, UnitPriceLKR=10, ExchangeRate=1, UnitOfMeasure="M",
                       PaymentTermsDays=30, PurchaseOrderStatus="Open", ItemStatus="Partial")
        for suffix, qty, received, accepted, rejected in [
            ("1", 100, 80, 75, 5), ("2", 50, 40, 40, 0)
        ]:
            fact("PurchaseOrder", **po_base, PurchaseOrderItemID=id_("POI"+suffix),
                 OrderedQuantity=qty, ReceivedQuantity=received, AcceptedQuantity=accepted,
                 RejectedQuantity=rejected, OutstandingQuantity=qty-received,
                 PurchaseAmount=qty*10, PurchaseAmountLKR=qty*10)

        for suffix, actual, lead, delay, timely in [
            ("1", DUE, 1, 0, 1), ("2", CUT, 2, 1, 0), ("3", -3, None, None, None)
        ]:
            fact("InboundDelivery", DispatchDateKey=DISPATCH, ExpectedDeliveryDateKey=DUE,
                 ActualDeliveryDateKey=actual, SupplierKey=old_supplier, WarehouseKey=wh,
                 FactoryKey=factory, InboundDeliveryID=id_("IB"+suffix), PurchaseOrderID=po_id,
                 DeliveryLeadTimeDays=lead, DeliveryDelayDays=delay, IsDelivered=int(actual>0),
                 IsOnTime=timely, DeliveryStatus="Delivered" if actual>0 else "Pending")
        for suffix, receipt, received, accepted in [("1", DUE, 80, 75), ("2", CUT, 40, 40)]:
            fact("GoodsReceipt", ReceiptDateKey=receipt, SupplierKey=old_supplier,
                 MaterialKey=material, WarehouseKey=wh, FactoryKey=factory,
                 GoodsReceiptID=id_("GR"+suffix), GoodsReceiptItemID=id_("GRI"+suffix),
                 InboundDeliveryID=id_("IB"+suffix), PurchaseOrderID=po_id,
                 PurchaseOrderItemID=id_("POI"+suffix), ReceivedQuantity=received,
                 AcceptedQuantity=accepted, RejectedQuantity=received-accepted, UnitCostLKR=10,
                 ReceivedValueLKR=received*10, AcceptedValueLKR=accepted*10,
                 UnitOfMeasure="M", ReceiptStatus="Received")

        for suffix, direction, move_key, opening, quantity, closing in [
            ("1", "IN", movement, 15, 20, 35), ("2", "OUT", movement_out, 35, 5, 30)
        ]:
            fact("InventoryMovement", MovementDateKey=CUT, WarehouseKey=wh,
                 FactoryKey=factory, ItemKey=item, MovementTypeKey=move_key,
                 MovementID=id_("MOV"+suffix), ReferenceType="TEST", ReferenceID=id_("REF"+suffix),
                 MovementQuantity=quantity, OpeningQuantity=opening, ClosingQuantity=closing,
                 UnitCostLKR=10, MovementValueLKR=quantity*10, OpeningValueLKR=opening*10,
                 ClosingValueLKR=closing*10, Direction=direction, UnitOfMeasure="M")

        for suffix, date, item_key, typ, business_id, stock, cost, unit in [
            ("Old", DUE, item, "MATERIAL", id_("M"), 15, 10, "M"),
            ("New", CUT, item, "MATERIAL", id_("M"), 30, 10, "M"),
            ("FG", CUT, product_item, "PRODUCT", id_("P"), 0, 6, "PCS")
        ]:
            fact("InventorySnapshot", SnapshotDateKey=date, WarehouseKey=wh, FactoryKey=factory,
                 ItemKey=item_key, SnapshotID=id_("SN"+suffix), WarehouseID=id_("W"),
                 ItemType=typ, ItemID=business_id, StockQuantity=stock, AverageUnitCostLKR=cost,
                 InventoryValueLKR=stock*cost, UnitOfMeasure=unit)
        for suffix, effective, mat, mid, reorder in [
            ("Old", 20250101, material, id_("M"), 40),
            ("New", DUE, material, id_("M"), 60),
            ("Missing", DUE, missing_material, id_("MX"), 60),
            ("Future", FUTURE, material, id_("M"), 80)
        ]:
            fact("InventoryPolicy", EffectiveDateKey=effective, WarehouseKey=wh, FactoryKey=factory,
                 MaterialKey=mat, PreferredSupplierKey=supplier, PolicyID=id_("POL"+suffix),
                 WarehouseID=id_("W"), MaterialID=mid, AverageDailyDemand=10, DailyDemandStd=1,
                 LeadTimeDays=3, TargetServiceLevel=Decimal("0.95"), SafetyStock=20,
                 ReorderPoint=reorder, TargetStock=150, MinimumOrderQuantity=50, CoverageDays=15,
                 UnitOfMeasure="M", PolicyStatus="Active")

        # Two operation rows have unequal ideal cycles: quantity quality is not
        # identical to time-weighted quality. A zero-output group tests NULL.
        for suffix, prod, plan_qty, made, good, planned, down, idle, operating, cycle, loss in [
            ("1", product, 80, 60, 54, 100, 10, 10, 80, 1, 5),
            ("2", product, 100, 60, 30, 200, 20, 30, 150, 2, 7),
            ("0", -1, 0, 0, 0, 0, 0, 0, 0, 1, 0)
        ]:
            plan = id_("PLAN"+suffix)
            order = id_("PROD"+suffix)
            dims = dict(FactoryKey=factory, ProductionLineKey=line, ProductKey=prod)
            cost = 1000 if made else 0
            fact("ProductionPlan", PlanDateKey=CUT, **dims, PlanID=plan,
                 PlannedQuantity=plan_qty, PlannedMinutes=planned, PlanStatus="Complete")
            fact("ProductionOrder", ProductionDateKey=CUT, **dims, ProductionOrderID=order,
                 PlanID=plan, PlannedQuantity=plan_qty, ProducedQuantity=made,
                 AcceptedQuantity=good, RejectedQuantity=made-good,
                 MaterialCostLKR=cost*Decimal("0.8"), LabourCostLKR=cost*Decimal("0.1"),
                 OverheadCostLKR=cost*Decimal("0.1"), TotalProductionCostLKR=cost,
                 ActualUnitCostLKR=None if not good else Decimal(cost)/good,
                 StandardUnitCostLKR=6, ProductionLossLKR=loss, ProductionStatus="Complete")
            fact("ProductionOperation", OperationDateKey=CUT, **dims, OperationID=id_("OP"+suffix),
                 ProductionOrderID=order, OperationName="Assembly", PlannedMinutes=planned,
                 DowntimeMinutes=down, IdleMinutes=idle, OperatingMinutes=operating,
                 IdealCycleTimeMinutes=cycle, IdealProductionMinutes=cycle*made,
                 ProducedQuantity=made, AcceptedQuantity=good)

        fact("MaterialConsumption", ConsumptionDateKey=CUT, FactoryKey=factory, WarehouseKey=wh,
             ProductionLineKey=line, ProductKey=product, MaterialKey=material,
             ConsumptionID=id_("CON"), ProductionOrderID=id_("PROD1"), ConsumedQuantity=5,
             UnitCostLKR=10, ConsumptionCostLKR=50, UnitOfMeasure="M")

        fact("QualityInspection", InspectionDateKey=CUT, FactoryKey=factory,
             ItemKey=product_item, InspectionTypeKey=inspection, InspectionID=id_("QI"),
             ReferenceID=id_("PROD1"), InspectedQuantity=100, AcceptedQuantity=90,
             RejectedQuantity=10, UnitOfMeasure="PCS", InspectionStatus="Complete")
        for suffix, key, qty in [("1", defect_a, 6), ("2", defect_b, 4)]:
            fact("QualityDefect", InspectionDateKey=CUT, FactoryKey=factory, ItemKey=product_item,
                 InspectionTypeKey=inspection, DefectCategoryKey=key, DefectID=id_("QD"+suffix),
                 InspectionID=id_("QI"), DefectQuantity=qty, UnitOfMeasure="PCS")

        # One multiline OTIF pass, one late/partial failure, one not due,
        # and one overdue order with no outbound deliveries.
        for order_suffix, line_suffix, qty, dispatched, delivered, due in [
            ("A", "A1", 60, 60, 60, DUE), ("A", "A2", 40, 40, 40, DUE),
            ("B", "B1", 50, 40, 30, DUE), ("C", "C1", 20, 0, 0, FUTURE),
            ("D", "D1", 25, 0, 0, DUE)
        ]:
            fact("SalesOrder", OrderDateKey=DISPATCH, RequestedDeliveryDateKey=due,
                 CustomerKey=customer, ProductKey=product, CurrencyKey=-1,
                 SalesOrderID=id_("SO"+order_suffix), SalesOrderItemID=id_("SI"+line_suffix),
                 OrderedQuantity=qty, DispatchedQuantity=dispatched,
                 DeliveredQuantity=delivered, OutstandingQuantity=qty-dispatched,
                 UnitPrice=10, NetUnitPrice=10, DiscountRate=0, ExchangeRate=1,
                 OrderAmount=qty*10, OrderAmountLKR=qty*10, UnitOfMeasure="PCS",
                 PaymentTermsDays=30, SalesStatus="Open", ItemStatus="Open")

        for suffix, order_suffix, line_suffix, qty, actual, lead, delay, timely in [
            ("1", "A", "A1", 60, DUE, 1, 0, 1),
            ("2", "A", "A2", 40, DUE, 1, 0, 1),
            ("3", "B", "B1", 30, CUT, 2, 1, 0),
            ("4", "B", "B1", 10, -3, None, None, None)
        ]:
            outbound = id_("OD"+suffix)
            so = id_("SO"+order_suffix)
            fact("OutboundDelivery", DispatchDateKey=DISPATCH, RequestedDeliveryDateKey=DUE,
                 CustomerKey=customer, ProductKey=product, WarehouseKey=wh, FactoryKey=factory,
                 OutboundDeliveryID=outbound, OutboundDeliveryItemID=id_("ODI"+suffix),
                 SalesOrderID=so, SalesOrderItemID=id_("SI"+line_suffix),
                 DispatchedQuantity=qty, UnitCostLKR=6, COGSLKR=qty*6, UnitOfMeasure="PCS",
                 DeliveryStatus="Dispatched")
            fact("Shipment", ShipmentDateKey=DISPATCH, ExpectedArrivalDateKey=DUE,
                 ActualArrivalDateKey=actual, CustomerKey=customer, WarehouseKey=wh,
                 FactoryKey=factory, TransportModeKey=transport, DestinationGeographyKey=geography,
                 ShipmentID=id_("SHIP"+suffix), OutboundDeliveryID=outbound, SalesOrderID=so,
                 FreightCostLKR=10, ShipmentLeadTimeDays=lead, ShipmentDelayDays=delay,
                 IsDelivered=int(actual>0), IsOnTime=timely,
                 ShipmentStatus="Delivered" if actual>0 else "In Transit")
            fact("SalesInvoice", InvoiceDateKey=DISPATCH, PaymentDueDateKey=FUTURE,
                 CustomerKey=customer, ProductKey=product, WarehouseKey=wh, FactoryKey=factory,
                 CurrencyKey=-1, InvoiceID=id_("INV"+suffix), SalesOrderID=so,
                 OutboundDeliveryID=outbound, InvoicedQuantity=qty,
                 InvoiceAmount=qty*10, RevenueLKR=qty*10, COGSLKR=qty*6,
                 GrossProfitLKR=qty*4, ExchangeRate=1, InvoiceStatus="Issued")

        for suffix, version, amount in [("1", "Original", 50), ("2", "Revised", 70)]:
            fact("DepartmentBudget", BudgetMonthDateKey=20251201, FactoryKey=factory,
                 DepartmentKey=department, ExpenseCategoryKey=expense_category, CurrencyKey=-1,
                 BudgetID=id_("BUD"+suffix), BudgetAmountLKR=amount, FiscalYear=2025,
                 BudgetVersion=version, BudgetStatus="Approved")
        for suffix, amount in [("1", 25), ("2", 35)]:
            fact("OperatingExpense", ExpenseDateKey=CUT, FactoryKey=factory,
                 DepartmentKey=department, ExpenseCategoryKey=expense_category, CurrencyKey=-1,
                 ExpenseID=id_("EXP"+suffix), BudgetID=id_("BUD1"), ExpenseAmountLKR=amount,
                 ExpenseStatus="Posted")

        yield dict(connection=connection, prefix=prefix, batch=batch, factory=factory,
                   warehouse=wh, old_supplier=old_supplier, supplier=supplier, customer=customer,
                   product=product, material=material, missing_material=missing_material, item=item,
                   line=line, inspection=inspection, transport=transport, geography=geography,
                   department=department, before=before,
                   before_month=before_month[0] if before_month else {})
    finally:
        # This also executes when fixture construction or any test fails.
        try:
            connection.rollback()
            check = one(connection, "SELECT COUNT_BIG(*) AS n FROM etl.BatchExecution WHERE BatchName=?",
                        (batch_name,))
            assert check["n"] == 0, "Test ETL batch was not rolled back."
            orphan_test = one(connection, "SELECT COUNT_BIG(*) AS n FROM dim.Factory WHERE FactoryID=?",
                              (prefix+"F",))
            assert orphan_test["n"] == 0, "Test dimension was not rolled back."
            connection.rollback()
        finally:
            connection.close()


def fetch(fixture_data, view, where="", params=()):
    return rows(fixture_data["connection"], "SELECT * FROM reporting."+view+" "+where, params)


def single(fixture_data, view, where="", params=()):
    result = fetch(fixture_data, view, where, params)
    assert len(result) == 1, result
    return result[0]


@pytest.mark.parametrize("view", VIEWS)
def test_view_exists_and_is_queryable(fixture_data, view):
    con = fixture_data["connection"]
    assert one(con, "SELECT COUNT(*) AS n FROM sys.views WHERE schema_id=SCHEMA_ID('reporting') AND name=?",
               (view,))["n"] == 1
    one(con, f"SELECT COUNT_BIG(*) AS n FROM reporting.{view}")


@pytest.mark.parametrize("view,grain", GRAINS.items())
def test_view_grain(fixture_data, view, grain):
    con = fixture_data["connection"]
    assert one(con, f"""SELECT COUNT_BIG(*) AS n FROM
        (SELECT {grain} FROM reporting.{view} GROUP BY {grain} HAVING COUNT_BIG(*)>1) x""")["n"] == 0


def test_context(fixture_data):
    assert single(fixture_data, "vw_ReportingContext")["AsOfDateKey"] == CUT


def test_procurement_aggregation_and_historical_supplier(fixture_data):
    t = fixture_data
    row = single(t, "vw_ProcurementMonthly", "WHERE SupplierKey=? AND FactoryKey=?",
                 (t["old_supplier"], t["factory"]))
    assert row["PurchaseOrderItems"] == 2
    assert row["PurchaseOrders"] == 1
    assert row["ProcurementValueLKR"] == 1500
    assert row["SupplierName"] == t["prefix"]+"OldSupplier"
    assert row["SupplierRating"] == "B"


def test_po_balance_and_receipt_rejection(fixture_data):
    t = fixture_data
    row = single(t, "vw_PurchaseOrderFulfillment", "WHERE PurchaseOrderItemID=?",
                 (t["prefix"]+"POI1",))
    assert row["OutstandingQuantity"] == 20
    assert row["OrderedQuantity"] == row["ReceivedQuantity"] + row["OutstandingQuantity"]
    assert row["ReceivedQuantity"] == row["AcceptedQuantity"] + row["RejectedQuantity"]
    close_to(row["ReceiptFulfillmentPct"], 80)
    close_to(row["RejectionPct"], 6.25)


def test_goods_receipt_weighted_rejection(fixture_data):
    t = fixture_data
    row = single(t, "vw_GoodsReceiptMonthly", "WHERE SupplierKey=? AND MaterialKey=?",
                 (t["old_supplier"], t["material"]))
    assert (row["ReceiptItems"], row["ReceivedQuantity"], row["AcceptedQuantity"],
            row["RejectedQuantity"]) == (2, 120, 115, 5)
    assert row["AcceptedValueLKR"] == 1150
    close_to(row["RejectionPct"], Decimal(5)*100/120)


def test_inbound_delivery_completed_denominator(fixture_data):
    t = fixture_data
    row = single(t, "vw_InboundDeliveryMonthly", "WHERE SupplierKey=? AND FactoryKey=?",
                 (t["old_supplier"], t["factory"]))
    assert (row["TotalDeliveries"], row["CompletedDeliveries"], row["OnTimeDeliveries"]) == (3, 2, 1)
    close_to(row["OnTimeDeliveryPct"], 50)
    close_to(row["AverageLeadTimeDays"], 1.5)


def test_inventory_movement_flow(fixture_data):
    t = fixture_data
    row = single(t, "vw_InventoryMovementMonthly", "WHERE WarehouseKey=? AND ItemKey=?",
                 (t["warehouse"], t["item"]))
    assert (row["InboundQuantity"], row["OutboundQuantity"], row["NetMovementQuantity"]) == (20, 5, 15)
    assert (row["InboundValueLKR"], row["OutboundValueLKR"]) == (200, 50)


def test_snapshot_semi_additive(fixture_data):
    t = fixture_data
    rs = fetch(t, "vw_InventoryPosition", "WHERE WarehouseKey=?", (t["warehouse"],))
    assert len(rs) == 2
    assert all(r["SnapshotDateKey"] == CUT for r in rs)
    assert sum(r["InventoryValueLKR"] for r in rs) == 300
    assert sum(r["IsZeroStock"] for r in rs) == 1


def test_replenishment_latest_effective_policy(fixture_data):
    t = fixture_data
    row = single(t, "vw_InventoryReplenishment", "WHERE WarehouseKey=? AND MaterialKey=?",
                 (t["warehouse"], t["material"]))
    assert row["PolicyID"] == t["prefix"]+"POLNew"
    assert row["PreferredSupplierKey"] == t["supplier"]
    assert row["StockQuantity"] == 30
    assert row["OpenPurchaseQuantity"] == 30
    assert row["InventoryPositionQuantity"] == 60
    assert row["RecommendedOrderQuantity"] == 90
    assert row["ReplenishmentStatus"] == "Reorder"
    close_to(row["StockCoverageDays"], 3)


def test_missing_snapshot_is_not_zero_stock(fixture_data):
    t = fixture_data
    row = single(t, "vw_InventoryReplenishment", "WHERE WarehouseKey=? AND MaterialKey=?",
                 (t["warehouse"], t["missing_material"]))
    assert row["StockQuantity"] is None
    assert row["InventoryPositionQuantity"] is None
    assert row["RecommendedOrderQuantity"] is None
    assert row["ReplenishmentStatus"] == "Missing Snapshot"


def test_production_plan(fixture_data):
    t = fixture_data
    row = single(t, "vw_ProductionPlanMonthly", "WHERE FactoryKey=? AND ProductKey=?",
                 (t["factory"], t["product"]))
    assert (row["ProductionPlans"], row["PlannedQuantity"], row["PlannedMinutes"]) == (2, 180, 300)


def test_production_cost_and_output(fixture_data):
    t = fixture_data
    row = single(t, "vw_ProductionMonthly", "WHERE FactoryKey=? AND ProductKey=?",
                 (t["factory"], t["product"]))
    assert row["ProductionOrders"] == 2
    assert (row["ProducedQuantity"], row["AcceptedQuantity"], row["RejectedQuantity"]) == (120, 84, 36)
    assert row["TotalProductionCostLKR"] == 2000
    close_to(row["PlanAttainmentPct"], Decimal(120)*100/180)
    close_to(row["CostPerGoodUnitLKR"], Decimal(2000)/84)
    close_to(row["RejectionPct"], 30)


def test_weighted_oee(fixture_data):
    t = fixture_data
    row = single(t, "vw_ProductionOEEMonthly", "WHERE FactoryKey=? AND ProductKey=?",
                 (t["factory"], t["product"]))
    assert (row["PlannedMinutes"], row["OperatingMinutes"], row["IdealProductionMinutes"],
            row["ProductiveIdealMinutes"]) == (300, 230, 180, 114)
    close_to(row["AvailabilityPct"], Decimal(230)*100/300)
    close_to(row["PerformancePct"], Decimal(180)*100/230)
    close_to(row["QualityPct"], 70)
    close_to(row["TimeWeightedQualityPct"], Decimal(114)*100/180)
    close_to(row["OEEPct"], 38)


def test_zero_denominator_oee_and_cost(fixture_data):
    t = fixture_data
    row = single(t, "vw_ProductionOEEMonthly", "WHERE FactoryKey=? AND ProductKey=-1",
                 (t["factory"],))
    for col in ("AvailabilityPct", "PerformancePct", "QualityPct", "TimeWeightedQualityPct", "OEEPct"):
        assert row[col] is None
    row = single(t, "vw_ProductionMonthly", "WHERE FactoryKey=? AND ProductKey=-1",
                 (t["factory"],))
    assert row["CostPerGoodUnitLKR"] is None
    assert row["PlanAttainmentPct"] is None


def test_material_consumption(fixture_data):
    t = fixture_data
    row = single(t, "vw_MaterialConsumptionMonthly", "WHERE FactoryKey=? AND MaterialKey=?",
                 (t["factory"], t["material"]))
    assert (row["ConsumedQuantity"], row["ConsumptionCostLKR"]) == (5, 50)


def test_quality_rate(fixture_data):
    t = fixture_data
    row = single(t, "vw_QualityMonthly", "WHERE FactoryKey=? AND InspectionTypeKey=?",
                 (t["factory"], t["inspection"]))
    assert (row["InspectedQuantity"], row["AcceptedQuantity"], row["RejectedQuantity"]) == (100, 90, 10)
    close_to(row["AcceptancePct"], 90)
    close_to(row["RejectionPct"], 10)


def test_pareto(fixture_data):
    t = fixture_data
    rs = fetch(t, "vw_DefectPareto", "WHERE InspectionTypeKey=? ORDER BY DefectRank",
               (t["inspection"],))
    assert [r["DefectQuantity"] for r in rs] == [6, 4]
    assert [r["CumulativeSharePct"] for r in rs] == [60, 100]


def test_sales_revenue_margin(fixture_data):
    t = fixture_data
    r = single(t, "vw_SalesMonthly", "WHERE CustomerKey=? AND FactoryKey=?",
               (t["customer"], t["factory"]))
    assert (r["InvoiceCount"], r["InvoicedQuantity"], r["RevenueLKR"],
            r["COGSLKR"], r["GrossProfitLKR"]) == (4, 140, 1400, 840, 560)
    close_to(r["GrossMarginPct"], 40)


@pytest.mark.parametrize("suffix,status", [("A","Pass"),("B","Fail"),("C","Not Yet Due"),("D","Fail")])
def test_otif_order_classification(fixture_data, suffix, status):
    t = fixture_data
    r = single(t, "vw_OrderFulfillment", "WHERE SalesOrderID=?", (t["prefix"]+"SO"+suffix,))
    assert r["OTIFStatus"] == status
    assert r["HeaderConsistent"] == 1
    if suffix=="A":
        assert r["OrderItems"] == 2
        assert r["OnTimeDeliveredQuantity"] == 100
    if suffix=="B":
        assert r["OnTimeDeliveredQuantity"] == 0
        assert r["InTransitQuantity"] == 10


def test_order_quantity_reconciliation(fixture_data):
    t = fixture_data
    rs = fetch(t, "vw_OrderFulfillment", "WHERE CustomerKey=?", (t["customer"],))
    assert len(rs) == 4
    expected = dict(OrderedQuantity=195, DispatchedQuantity=140, DeliveredQuantity=130,
                    OutstandingQuantity=55, UndeliveredQuantity=65, InTransitQuantity=10,
                    OverdueQuantity=45, OrderValueLKR=1950)
    for col, value in expected.items():
        assert sum(r[col] for r in rs) == value
    for r in rs:
        assert r["DispatchedQuantity"] == r["RecordedDispatchedQuantity"]
        assert r["DeliveredQuantity"] == r["RecordedDeliveredQuantity"]
        assert r["OutstandingQuantity"] == r["RecordedOutstandingQuantity"]


def test_product_demand(fixture_data):
    t = fixture_data
    r = single(t, "vw_ProductDemandMonthly", "WHERE ProductKey=?", (t["product"],))
    assert (r["OrderItems"], r["OrderedQuantity"], r["DispatchedQuantity"], r["OutstandingQuantity"]) == (5, 195, 140, 55)


def test_shipment_metrics(fixture_data):
    t = fixture_data
    r = single(t, "vw_ShipmentMonthly", "WHERE TransportModeKey=? AND DestinationGeographyKey=?",
               (t["transport"], t["geography"]))
    assert (r["TotalShipments"], r["CompletedShipments"], r["OnTimeShipments"]) == (4, 3, 2)
    assert r["FreightCostLKR"] == 40
    close_to(r["ShipmentOnTimePct"], Decimal(2)*100/3)
    close_to(r["AverageLeadTimeDays"], Decimal(4)/3)
    close_to(r["AverageFreightPerShipmentLKR"], 10)


def test_budget_version_and_actuals(fixture_data):
    t = fixture_data
    r = single(t, "vw_BudgetVariance", "WHERE BudgetID=?", (t["prefix"]+"BUD1",))
    assert (r["ExpenseCount"], r["ActualExpenseLKR"], r["BudgetVarianceLKR"]) == (2, 60, 10)
    close_to(r["BudgetUtilizationPct"], 120)
    close_to(r["BudgetVariancePct"], 20)
    assert r["VarianceStatus"] == "Unfavorable"
    r2 = single(t, "vw_BudgetVariance", "WHERE BudgetID=?", (t["prefix"]+"BUD2",))
    assert r2["BudgetVersion"] == "Revised"
    assert r2["ActualExpenseLKR"] == 0
    assert r2["BudgetVarianceLKR"] == -70


FINANCIAL_DELTA = dict(RevenueLKR=1400, COGSLKR=840, GrossProfitLKR=560,
                       FreightCostLKR=40, OperatingExpenseLKR=60,
                       ProductionLossLKR=12, OperatingProfitLKR=448)


def test_monthly_financials_no_fanout(fixture_data):
    t = fixture_data
    r = single(t, "vw_MonthlyFinancials", "WHERE YearMonthKey=?", (MONTH,))
    for col, delta in FINANCIAL_DELTA.items():
        assert r[col] - (t["before_month"].get(col) or 0) == delta
    assert r["OperatingProfitLKR"] == (r["GrossProfitLKR"] - r["FreightCostLKR"]
                                      - r["OperatingExpenseLKR"] - r["ProductionLossLKR"])


def test_executive_kpi_rollup(fixture_data):
    t = fixture_data
    r = single(t, "vw_ExecutiveKPIs")
    expected = {**FINANCIAL_DELTA, "ProcurementValueLKR":1500, "SalesOrders":4,
                "OrderedQuantity":195, "DispatchedQuantity":140, "DeliveredQuantity":130,
                "OutstandingQuantity":55, "OverdueQuantity":45,
                "EligibleOTIFOrders":3, "PassedOTIFOrders":1,
                "PlannedQuantity":180, "ProducedQuantity":120, "AcceptedQuantity":84,
                "TotalProductionCostLKR":2000}
    for col, delta in expected.items():
        assert r[col] - (t["before"].get(col) or 0) == delta
    close_to(r["OTIFPct"], Decimal(r["PassedOTIFOrders"])*100/r["EligibleOTIFOrders"])
    con = t["connection"]
    v = one(con, """SELECT SUM(ProductiveIdealMinutes) AS good,
                           SUM(PlannedMinutes) AS planned FROM reporting.vw_ProductionOEEMonthly;""")
    close_to(r["OEEPct"], v["good"]*100/v["planned"])


def test_warehouse_only_dependencies(fixture_data):
    con = fixture_data["connection"]
    r = one(con, """SELECT COUNT_BIG(*) AS n
    FROM sys.sql_expression_dependencies d
    JOIN sys.views v ON v.object_id=d.referencing_id
    WHERE v.schema_id=SCHEMA_ID('reporting')
      AND (d.referenced_database_name IS NOT NULL OR d.referenced_server_name IS NOT NULL);""")
    assert r["n"] == 0
