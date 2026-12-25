"""Phase 08: read-only ETL integration tests against the loaded warehouse.

Run after the initial load AND one unchanged snapshot rerun.
No test data is inserted and no warehouse records are deleted.
"""
from decimal import Decimal
import pytest
from src.database.connection import get_connection

TARGETS = [
    ('ref.SupplierMaterial', 'SupplierMaterialID', 'staging.supplier_materials', 'supplier_material_id'),
    ('ref.BillOfMaterials', 'BOMID', 'staging.bill_of_materials', 'bom_id'),
    ('ref.ExchangeRate', 'ExchangeRateID', 'staging.exchange_rates', 'exchange_rate_id'),
    ('fact.PurchaseOrder', 'PurchaseOrderItemID', 'staging.purchase_order_items', 'po_item_id'),
    ('fact.InboundDelivery', 'InboundDeliveryID', 'staging.inbound_deliveries', 'ibd_id'),
    ('fact.GoodsReceipt', 'GoodsReceiptItemID', 'staging.goods_receipt_items', 'grn_item_id'),
    ('fact.InventoryMovement', 'MovementID', 'staging.inventory_movements', 'movement_id'),
    ('fact.InventorySnapshot', 'SnapshotID', 'staging.inventory_snapshots', 'snapshot_id'),
    ('fact.InventoryPolicy', 'PolicyID', 'staging.inventory_policies', 'policy_id'),
    ('fact.ProductionPlan', 'PlanID', 'staging.production_plans', 'plan_id'),
    ('fact.ProductionOrder', 'ProductionOrderID', 'staging.production_orders', 'production_order_id'),
    ('fact.ProductionOperation', 'OperationID', 'staging.production_operations', 'operation_id'),
    ('fact.MaterialConsumption', 'ConsumptionID', 'staging.material_consumption', 'consumption_id'),
    ('fact.QualityInspection', 'InspectionID', 'staging.quality_inspections', 'inspection_id'),
    ('fact.QualityDefect', 'DefectID', 'staging.quality_defects', 'defect_id'),
    ('fact.SalesOrder', 'SalesOrderItemID', 'staging.sales_order_items', 'sales_order_item_id'),
    ('fact.OutboundDelivery', 'OutboundDeliveryItemID', 'staging.outbound_delivery_items', 'obd_item_id'),
    ('fact.SalesInvoice', 'InvoiceID', 'staging.sales_invoices', 'invoice_id'),
    ('fact.Shipment', 'ShipmentID', 'staging.shipments', 'shipment_id'),
    ('fact.DepartmentBudget', 'BudgetID', 'staging.department_budgets', 'budget_id'),
    ('fact.OperatingExpense', 'ExpenseID', 'staging.operating_expenses', 'expense_id'),
]

DIMENSION_KEYS = [
    ('fact.DepartmentBudget', 'BudgetMonthDateKey', ''),
    ('fact.DepartmentBudget', 'CurrencyKey', ''),
    ('fact.DepartmentBudget', 'DepartmentKey', ''),
    ('fact.DepartmentBudget', 'ExpenseCategoryKey', ''),
    ('fact.DepartmentBudget', 'FactoryKey', ''),
    ('fact.GoodsReceipt', 'FactoryKey', ''),
    ('fact.GoodsReceipt', 'MaterialKey', ''),
    ('fact.GoodsReceipt', 'ReceiptDateKey', ''),
    ('fact.GoodsReceipt', 'SupplierKey', ''),
    ('fact.GoodsReceipt', 'WarehouseKey', ''),
    ('fact.InboundDelivery', 'ActualDeliveryDateKey', '-3'),
    ('fact.InboundDelivery', 'DispatchDateKey', ''),
    ('fact.InboundDelivery', 'ExpectedDeliveryDateKey', ''),
    ('fact.InboundDelivery', 'FactoryKey', ''),
    ('fact.InboundDelivery', 'SupplierKey', ''),
    ('fact.InboundDelivery', 'WarehouseKey', ''),
    ('fact.InventoryMovement', 'FactoryKey', ''),
    ('fact.InventoryMovement', 'ItemKey', ''),
    ('fact.InventoryMovement', 'MovementDateKey', ''),
    ('fact.InventoryMovement', 'MovementTypeKey', ''),
    ('fact.InventoryMovement', 'WarehouseKey', ''),
    ('fact.InventoryPolicy', 'EffectiveDateKey', ''),
    ('fact.InventoryPolicy', 'FactoryKey', ''),
    ('fact.InventoryPolicy', 'MaterialKey', ''),
    ('fact.InventoryPolicy', 'PreferredSupplierKey', ''),
    ('fact.InventoryPolicy', 'WarehouseKey', ''),
    ('fact.InventorySnapshot', 'FactoryKey', ''),
    ('fact.InventorySnapshot', 'ItemKey', ''),
    ('fact.InventorySnapshot', 'SnapshotDateKey', ''),
    ('fact.InventorySnapshot', 'WarehouseKey', ''),
    ('fact.MaterialConsumption', 'ConsumptionDateKey', ''),
    ('fact.MaterialConsumption', 'FactoryKey', ''),
    ('fact.MaterialConsumption', 'MaterialKey', ''),
    ('fact.MaterialConsumption', 'ProductionLineKey', ''),
    ('fact.MaterialConsumption', 'ProductKey', ''),
    ('fact.MaterialConsumption', 'WarehouseKey', ''),
    ('fact.OperatingExpense', 'CurrencyKey', ''),
    ('fact.OperatingExpense', 'DepartmentKey', ''),
    ('fact.OperatingExpense', 'ExpenseCategoryKey', ''),
    ('fact.OperatingExpense', 'ExpenseDateKey', ''),
    ('fact.OperatingExpense', 'FactoryKey', ''),
    ('fact.OutboundDelivery', 'CustomerKey', ''),
    ('fact.OutboundDelivery', 'DispatchDateKey', ''),
    ('fact.OutboundDelivery', 'FactoryKey', ''),
    ('fact.OutboundDelivery', 'ProductKey', ''),
    ('fact.OutboundDelivery', 'RequestedDeliveryDateKey', ''),
    ('fact.OutboundDelivery', 'WarehouseKey', ''),
    ('fact.ProductionOperation', 'FactoryKey', ''),
    ('fact.ProductionOperation', 'OperationDateKey', ''),
    ('fact.ProductionOperation', 'ProductionLineKey', ''),
    ('fact.ProductionOperation', 'ProductKey', ''),
    ('fact.ProductionOrder', 'FactoryKey', ''),
    ('fact.ProductionOrder', 'ProductionDateKey', ''),
    ('fact.ProductionOrder', 'ProductionLineKey', ''),
    ('fact.ProductionOrder', 'ProductKey', ''),
    ('fact.ProductionPlan', 'FactoryKey', ''),
    ('fact.ProductionPlan', 'PlanDateKey', ''),
    ('fact.ProductionPlan', 'ProductionLineKey', ''),
    ('fact.ProductionPlan', 'ProductKey', ''),
    ('fact.PurchaseOrder', 'CurrencyKey', ''),
    ('fact.PurchaseOrder', 'ExpectedDeliveryDateKey', ''),
    ('fact.PurchaseOrder', 'FactoryKey', ''),
    ('fact.PurchaseOrder', 'MaterialKey', ''),
    ('fact.PurchaseOrder', 'OrderDateKey', ''),
    ('fact.PurchaseOrder', 'SupplierKey', ''),
    ('fact.PurchaseOrder', 'WarehouseKey', ''),
    ('fact.QualityDefect', 'DefectCategoryKey', ''),
    ('fact.QualityDefect', 'FactoryKey', ''),
    ('fact.QualityDefect', 'InspectionDateKey', ''),
    ('fact.QualityDefect', 'InspectionTypeKey', ''),
    ('fact.QualityDefect', 'ItemKey', ''),
    ('fact.QualityInspection', 'FactoryKey', ''),
    ('fact.QualityInspection', 'InspectionDateKey', ''),
    ('fact.QualityInspection', 'InspectionTypeKey', ''),
    ('fact.QualityInspection', 'ItemKey', ''),
    ('fact.SalesInvoice', 'CurrencyKey', ''),
    ('fact.SalesInvoice', 'CustomerKey', ''),
    ('fact.SalesInvoice', 'FactoryKey', ''),
    ('fact.SalesInvoice', 'InvoiceDateKey', ''),
    ('fact.SalesInvoice', 'PaymentDueDateKey', ''),
    ('fact.SalesInvoice', 'ProductKey', ''),
    ('fact.SalesInvoice', 'WarehouseKey', ''),
    ('fact.SalesOrder', 'CurrencyKey', ''),
    ('fact.SalesOrder', 'CustomerKey', ''),
    ('fact.SalesOrder', 'OrderDateKey', ''),
    ('fact.SalesOrder', 'ProductKey', ''),
    ('fact.SalesOrder', 'RequestedDeliveryDateKey', ''),
    ('fact.Shipment', 'ActualArrivalDateKey', '-3'),
    ('fact.Shipment', 'CustomerKey', ''),
    ('fact.Shipment', 'DestinationGeographyKey', '-1'),
    ('fact.Shipment', 'ExpectedArrivalDateKey', ''),
    ('fact.Shipment', 'FactoryKey', ''),
    ('fact.Shipment', 'ShipmentDateKey', ''),
    ('fact.Shipment', 'TransportModeKey', '-1'),
    ('fact.Shipment', 'WarehouseKey', ''),
    ('ref.BillOfMaterials', 'MaterialKey', ''),
    ('ref.BillOfMaterials', 'ProductKey', ''),
    ('ref.ExchangeRate', 'BaseCurrencyKey', ''),
    ('ref.ExchangeRate', 'CurrencyKey', ''),
    ('ref.ExchangeRate', 'RateDateKey', ''),
    ('ref.SupplierMaterial', 'CurrencyKey', ''),
    ('ref.SupplierMaterial', 'MaterialKey', ''),
    ('ref.SupplierMaterial', 'SupplierKey', ''),
]

MASTER = [
    ("Factory","FactoryID","factories","factory_id",False),
    ("Warehouse","WarehouseID","warehouses","warehouse_id",False),
    ("ProductionLine","LineID","production_lines","line_id",False),
    ("Supplier","SupplierID","suppliers","supplier_id",True),
    ("Customer","CustomerID","customers","customer_id",True),
    ("Product","ProductID","products","product_id",True),
    ("Material","MaterialID","materials","material_id",True),
]

# Independent additive reconciliation, not derived from the load projections.
MEASURES = [
    ("fact.PurchaseOrder","PurchaseAmountLKR","purchase_order_items","line_amount_lkr"),
    ("fact.PurchaseOrder","OrderedQuantity","purchase_order_items","ordered_quantity"),
    ("fact.PurchaseOrder","ReceivedQuantity","purchase_order_items","received_quantity"),
    ("fact.PurchaseOrder","AcceptedQuantity","purchase_order_items","accepted_quantity"),
    ("fact.GoodsReceipt","ReceivedValueLKR","goods_receipt_items","received_value_lkr"),
    ("fact.GoodsReceipt","AcceptedValueLKR","goods_receipt_items","accepted_value_lkr"),
    ("fact.InventorySnapshot","InventoryValueLKR","inventory_snapshots","inventory_value_lkr"),
    ("fact.InventoryMovement","MovementValueLKR","inventory_movements","movement_value_lkr"),
    ("fact.MaterialConsumption","ConsumptionCostLKR","material_consumption","consumption_cost_lkr"),
    ("fact.ProductionOrder","TotalProductionCostLKR","production_orders","total_production_cost_lkr"),
    ("fact.ProductionOrder","ProducedQuantity","production_orders","produced_quantity"),
    ("fact.ProductionOrder","AcceptedQuantity","production_orders","accepted_quantity"),
    ("fact.ProductionOrder","ProductionLossLKR","production_orders","production_loss_lkr"),
    ("fact.ProductionOperation","PlannedMinutes","production_operations","planned_minutes"),
    ("fact.QualityInspection","RejectedQuantity","quality_inspections","rejected_quantity"),
    ("fact.QualityDefect","DefectQuantity","quality_defects","defect_quantity"),
    ("fact.SalesOrder","OrderAmountLKR","sales_order_items","line_amount_lkr"),
    ("fact.SalesOrder","OrderedQuantity","sales_order_items","ordered_quantity"),
    ("fact.SalesOrder","DispatchedQuantity","sales_order_items","dispatched_quantity"),
    ("fact.SalesOrder","DeliveredQuantity","sales_order_items","delivered_quantity"),
    ("fact.SalesInvoice","RevenueLKR","sales_invoices","revenue_lkr"),
    ("fact.SalesInvoice","COGSLKR","sales_invoices","cogs_lkr"),
    ("fact.SalesInvoice","GrossProfitLKR","sales_invoices","gross_profit_lkr"),
    ("fact.OutboundDelivery","COGSLKR","outbound_delivery_items","cogs_lkr"),
    ("fact.Shipment","FreightCostLKR","shipments","freight_cost_lkr"),
    ("fact.DepartmentBudget","BudgetAmountLKR","department_budgets","budget_amount_lkr"),
    ("fact.OperatingExpense","ExpenseAmountLKR","operating_expenses","expense_amount_lkr"),
]

@pytest.fixture(scope="module")
def connection():
    c=get_connection(database="IM_DW",autocommit=True)
    try:
        yield c
    finally:
        c.close()


def rows(c,sql,params=()):
    cursor=c.cursor()
    try:
        cursor.execute(sql,tuple(params))
        return [tuple(r) for r in cursor.fetchall()]
    finally:
        cursor.close()


def scalar(c,sql,params=()):
    result=rows(c,sql,params)
    assert len(result)==1 and len(result[0])==1
    return result[0][0]


@pytest.mark.parametrize("target,key,source,source_key",TARGETS)
def test_target_grain_reconciliation(connection,target,key,source,source_key):
    assert scalar(connection,f"SELECT COUNT_BIG(*) FROM {target}") == scalar(connection,f"SELECT COUNT_BIG(*) FROM {source}")
    assert scalar(connection,f"""SELECT COUNT_BIG(*) FROM(
        SELECT {source_key} FROM {source} EXCEPT SELECT {key} FROM {target}
    ) x""")==0
    assert scalar(connection,f"""SELECT COUNT_BIG(*) FROM(
        SELECT {key} FROM {target} EXCEPT SELECT {source_key} FROM {source}
    ) x""")==0
    assert scalar(connection,f"""SELECT COUNT_BIG(*) FROM(
        SELECT {key} FROM {target} GROUP BY {key} HAVING COUNT_BIG(*)>1
    ) x""")==0


@pytest.mark.parametrize("table,key,allowed_special",DIMENSION_KEYS)
def test_resolved_dimension_key(connection,table,key,allowed_special):
    # Only an unknown transport category or a genuinely pending actual date may be special.
    predicate=f"{key}<=0"
    if allowed_special:
        predicate+=f" AND {key}<>{allowed_special}"
    assert scalar(connection,f"SELECT COUNT_BIG(*) FROM {table} WHERE {predicate}")==0


@pytest.mark.parametrize("name,key,source,source_key,history",MASTER)
def test_master_dimension_coverage(connection,name,key,source,source_key,history):
    extra=" AND d.IsCurrent=1" if history else ""
    assert scalar(connection,f"""SELECT COUNT_BIG(*) FROM staging.{source} s
        WHERE NOT EXISTS(SELECT 1 FROM dim.{name} d WHERE d.{key}=s.{source_key}
            AND d.{name}Key>0 {extra})""")==0


def test_item_dimension_coverage(connection):
    for table,typ,col in [("products","PRODUCT","product_id"),("materials","MATERIAL","material_id")]:
        assert scalar(connection,f"""SELECT COUNT_BIG(*) FROM staging.{table} s
            WHERE NOT EXISTS(SELECT 1 FROM dim.Item i WHERE i.ItemType=?
                  AND i.ItemID=s.{col} AND i.ItemKey>0 AND i.IsCurrent=1)""",(typ,))==0


@pytest.mark.parametrize("target,target_col,source,source_col",MEASURES)
def test_additive_reconciliation(connection,target,target_col,source,source_col):
    a=scalar(connection,f"SELECT COALESCE(SUM(CONVERT(DECIMAL(28,6),{target_col})),0) FROM {target}")
    b=scalar(connection,f"SELECT COALESCE(SUM(CONVERT(DECIMAL(28,6),{source_col})),0) FROM staging.{source}")
    assert a==b


@pytest.mark.parametrize("source,target,column,target_key",[
    ("inbound_deliveries","InboundDelivery","actual_delivery_date","ActualDeliveryDateKey"),
    ("shipments","Shipment","actual_arrival_date","ActualArrivalDateKey"),
])
def test_pending_date_members(connection,source,target,column,target_key):
    assert scalar(connection,f"SELECT COUNT_BIG(*) FROM staging.{source} WHERE {column} IS NULL")==scalar(
        connection,f"SELECT COUNT_BIG(*) FROM fact.{target} WHERE {target_key}=-3")


def test_unknown_transport_member(connection):
    assert scalar(connection,"SELECT COUNT_BIG(*) FROM fact.Shipment WHERE TransportModeKey=-1")==scalar(
        connection,"SELECT COUNT_BIG(*) FROM staging.shipments WHERE transport_mode='Unknown'")

def test_shipment_geography_mapping(connection):
    """Verify shipment geography keys against source destinations."""

    failures = scalar(
        connection,
        """
        SELECT COUNT_BIG(*)

        FROM fact.Shipment AS f

        INNER JOIN staging.shipments AS s
            ON f.ShipmentID = s.shipment_id

        LEFT JOIN dim.Geography AS g
            ON g.CountryName = s.destination_country
            AND (
                g.GeographyKey > 0
                OR g.GeographyKey = -1
            )

        WHERE g.GeographyKey IS NULL
           OR f.DestinationGeographyKey <> g.GeographyKey;
        """,
    )

    assert failures == 0

def test_weighted_oee(connection):
    actual=scalar(connection,"SELECT OEEPct FROM reporting.vw_ExecutiveKPIs")
    expected=scalar(connection,"""SELECT CAST(
        CAST(SUM(ideal_cycle_time_minutes*CONVERT(DECIMAL(12,0),accepted_quantity)) AS DECIMAL(28,6))*100.0 /
        NULLIF(CAST(SUM(planned_minutes) AS DECIMAL(28,6)),0) AS DECIMAL(19,6))
        FROM staging.production_operations WHERE operation_date<='20251231'""")
    assert abs(actual-expected)<=Decimal("0.0001")


def test_financial_executive_reconciliation(connection):
    actual=scalar(connection,"SELECT OperatingProfitLKR FROM reporting.vw_ExecutiveKPIs")
    expected=scalar(connection,"""SELECT
        (SELECT CAST(SUM(gross_profit_lkr) AS DECIMAL(28,2)) FROM staging.sales_invoices)
        -(SELECT CAST(SUM(freight_cost_lkr) AS DECIMAL(28,2)) FROM staging.shipments)
        -(SELECT CAST(SUM(expense_amount_lkr) AS DECIMAL(28,2)) FROM staging.operating_expenses)
        -(SELECT CAST(SUM(production_loss_lkr) AS DECIMAL(28,2)) FROM staging.production_orders)""")
    assert actual==expected


def test_otif_baseline(connection):
    # These are the established 2023-2025 baseline order-level totals.
    result=rows(connection,"SELECT EligibleOTIFOrders,PassedOTIFOrders,OTIFPct FROM reporting.vw_ExecutiveKPIs")
    eligible,passed,pct=result[0]
    assert (eligible,passed)==(16460,3616)
    assert round(pct,2)==Decimal("21.97")


def test_audit_and_watermarks(connection):
    result=rows(connection,"""SELECT TOP(1) BatchID,BatchName,RecordsExtracted,RecordsInserted,RecordsUpdated,RecordsUnchanged
        FROM etl.BatchExecution WHERE BatchName LIKE 'Warehouse load from staging batch %'
        AND ExecutionStatus='SUCCESS' ORDER BY BatchID DESC""")
    assert len(result)==1
    batch,name,mapped,inserted,updated,unchanged=result[0]
    assert mapped==inserted+updated+unchanged
    actual=rows(connection,"""SELECT COUNT_BIG(*),SUM(RecordsExtracted),SUM(RecordsInserted),
        SUM(RecordsUpdated),SUM(RecordsUnchanged)
        FROM etl.TableLoadExecution WHERE BatchID=? AND ExecutionStatus='SUCCESS'""",(batch,))[0]
    assert actual==(37,mapped,inserted,updated,unchanged)
    assert scalar(connection,"""SELECT COUNT_BIG(*) FROM etl.LoadWatermark
      WHERE LastSuccessfulBatchID=? AND LastSuccessfulWatermark=?""",(batch,name.rsplit(" ",1)[-1]))==37
    assert scalar(connection,"SELECT COUNT_BIG(*) FROM etl.ErrorLog WHERE BatchID=?",(batch,))==0


def test_unchanged_snapshot_rerun(connection):
    result=rows(connection,"""SELECT TOP(2) BatchName,LoadType,RecordsExtracted,RecordsInserted,RecordsUpdated,RecordsUnchanged
        FROM etl.BatchExecution WHERE BatchName LIKE 'Warehouse load from staging batch %'
        AND ExecutionStatus='SUCCESS' ORDER BY BatchID DESC""")
    assert len(result)==2,"Run the unchanged snapshot replay before testing."
    current,previous=result
    assert current[0]==previous[0],"Replay must use the same staging batch."
    assert current[1]=="INCREMENTAL"
    assert current[3]==0 and current[4]==0
    assert current[2]==current[5]


def test_constraints_trusted(connection):
    assert scalar(connection,"SELECT COUNT_BIG(*) FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1")==0
    assert scalar(connection,"SELECT COUNT_BIG(*) FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1")==0
