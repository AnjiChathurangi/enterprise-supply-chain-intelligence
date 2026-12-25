"""Generate repeatable SQL Server 2022 Tabular deployment scripts from the Phase 08 schema contract.

Run from the repository root: python -m src.semantic.build_semantic_model
No external dependencies or credentials are required. This builds metadata only;
SSAS processing is executed separately in SSMS.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

DATABASE = "IM_Semantic"
DATA_SOURCE = "IM_DW"
CONTRACT = Path("data/processed/etl/etl_schema_contract.json")
OUTPUT = Path("semantic/ssas")
META = {"BatchID", "RowHash", "SourceSystem", "CreatedAtUTC", "UpdatedAtUTC"}
# These dates govern the observation grain. Other date roles are inactive.
PRIMARY_DATE = {
    "DepartmentBudget": "BudgetMonthDateKey", "GoodsReceipt": "ReceiptDateKey",
    "InboundDelivery": "DispatchDateKey", "InventoryMovement": "MovementDateKey",
    "InventoryPolicy": "EffectiveDateKey", "InventorySnapshot": "SnapshotDateKey",
    "MaterialConsumption": "ConsumptionDateKey", "OperatingExpense": "ExpenseDateKey",
    "OutboundDelivery": "DispatchDateKey", "ProductionOperation": "OperationDateKey",
    "ProductionOrder": "ProductionDateKey", "ProductionPlan": "PlanDateKey",
    "PurchaseOrder": "OrderDateKey", "QualityDefect": "InspectionDateKey",
    "QualityInspection": "InspectionDateKey", "SalesInvoice": "InvoiceDateKey",
    "SalesOrder": "OrderDateKey", "Shipment": "ShipmentDateKey",
    "ExchangeRate": "RateDateKey",
}
MONEY = '#,0.00;(#,0.00);0.00'
NUMBER = '#,0.###'
INTEGER = '#,0'
PERCENT = '0.00%;(0.00%);0.00%'


def quote(identifier):
    return "[" + identifier.replace("]", "]]") + "]"


def dtype(column):
    """Preserve fixed decimals through scale 4; retain higher precision as double."""
    typ = column["data_type"]
    if typ in {"tinyint", "smallint", "int", "bigint"}:
        return "int64"
    if typ in {"varchar", "nvarchar", "char", "nchar"}:
        return "string"
    if typ == "bit":
        return "boolean"
    if typ in {"date", "datetime", "datetime2", "smalldatetime"}:
        return "dateTime"
    if typ in {"decimal", "numeric", "money", "smallmoney"}:
        return "decimal" if (column.get("scale") or 0) <= 4 else "double"
    if typ in {"float", "real"}:
        return "double"
    raise ValueError(f"Unsupported column type: {column['column_name']} {typ}")


def relation(from_table, col, to_table, to_col, active=True):
    return {
        "name": f"{from_table}_{col}_{to_table}",
        "fromTable": from_table, "fromColumn": col, "fromCardinality": "many",
        "toTable": to_table, "toColumn": to_col, "toCardinality": "one",
        "isActive": active, "crossFilteringBehavior": "oneDirection",
    }


def partition(name, query):
    return {"name": name, "mode": "import",
            "source": {"type": "query", "query": query, "dataSource": DATA_SOURCE}}


def make_column(col, hidden=False, key=False, sorted_by=None):
    name = col["column_name"]
    t = dtype(col)
    result = {"name": name, "dataType": t, "sourceColumn": name,
              "summarizeBy": "none", "isHidden": hidden}
    if key:
        result["isKey"] = True
    if t == "dateTime":
        result["formatString"] = "yyyy-MM-dd" if col["data_type"] == "date" else "yyyy-MM-dd HH:mm:ss"
    elif name.endswith("LKR"):
        result["formatString"] = MONEY
    if sorted_by:
        result["sortByColumn"] = sorted_by
    return result


def select_expr(c):
    """Explicit conversion avoids OLE DB scale inference for currency and double."""
    name = quote(c["column_name"])
    t = dtype(c)
    if t == "decimal":
        return f"CAST({name} AS money) AS {name}"
    if t == "double":
        return f"CAST({name} AS float) AS {name}"
    return name


def hierarchy(name, fields):
    return {"name": name, "levels": [
        {"name": field, "ordinal": i, "column": field}
        for i, field in enumerate(fields)
    ]}


def physical_table(qualified, definition):
    schema, raw_name = qualified.split(".")
    name = "Calendar" if qualified == "dim.Date" else raw_name
    cols = [c for c in definition["columns"] if c["column_name"] not in META]
    source = f"{quote(schema)}.{quote(raw_name)}"
    query = "SELECT " + ", ".join(select_expr(c) for c in cols) + " FROM " + source
    if name == "Calendar":
        # Blank special dates cannot be part of a continuous marked Date table.
        query += " WHERE DateKey > 0 AND FullDate IS NOT NULL"
    elif raw_name in PRIMARY_DATE:
        # All transactional measures use the same explicit warehouse observation cutoff.
        d = quote(PRIMARY_DATE[raw_name])
        query += f" WHERE {d} BETWEEN 1 AND (SELECT AsOfDateKey FROM reporting.vw_ReportingContext)"
    pk = set(definition["primary_key"])
    sort = {"DayName": "DayOfWeek", "MonthName": "MonthNumber",
            "MonthShortName": "MonthNumber", "YearMonth": "YearMonthKey",
            "QuarterName": "QuarterNumber"} if name == "Calendar" else {}
    hidden = pk | {f["column_name"] for f in definition["foreign_keys"] if f["referenced_schema"] == "dim"}
    if name == "Calendar":
        hidden |= {"DayOfWeek", "MonthNumber", "QuarterNumber", "YearMonthKey"}
    items = []
    for c in cols:
        col = c["column_name"]
        # Only explicit measures should aggregate numeric facts.
        numeric_fact = schema != "dim" and dtype(c) in {"int64", "decimal", "double"}
        is_key = col == "FullDate" if name == "Calendar" else schema == "dim" and col in pk
        items.append(make_column(c, col in hidden or numeric_fact, is_key, sort.get(col)))
    result = {"name": name, "description": f"Imported from IM_DW.{qualified}",
              "columns": items, "partitions": [partition(name, query)]}
    if name == "Calendar":
        result["dataCategory"] = "Time"
        result["hierarchies"] = [hierarchy("Calendar hierarchy", ["YearNumber", "QuarterName", "MonthName", "FullDate"])]
    h = {
        "Factory": ("Factory geography", ["Country", "Location", "FactoryName"]),
        "Warehouse": ("Warehouse organization", ["FactoryName", "WarehouseName"]),
        "ProductionLine": ("Production organization", ["FactoryName", "LineName"]),
        "Customer": ("Customer geography", ["Country", "CustomerName"]),
        "Product": ("Product hierarchy", ["ProductCategory", "ProductName"]),
        "Material": ("Material hierarchy", ["MaterialCategory", "MaterialName"]),
        "Item": ("Item hierarchy", ["ItemType", "ItemCategory", "ItemName"]),
        "Supplier": ("Supplier geography", ["Country", "SupplierName"]),
    }
    if name in h:
        result["hierarchies"] = [hierarchy(*h[name])]
    return result


def view_table(name, view, types, hide, description):
    cols = []
    selected = []
    for column, typ in types.items():
        sqltype = {"int64": "bigint", "decimal": "money",
                   "double": "float", "boolean": "bit",
                   "dateTime": "date", "string": "nvarchar"}[typ]
        col = {"column_name": column, "data_type": sqltype}
        cols.append(make_column(col, column in hide or typ in {"int64","decimal","double"}))
        if typ in {"decimal", "double"}:
            selected.append(f"CAST({quote(column)} AS {sqltype}) AS {quote(column)}")
        else:
            selected.append(quote(column))
    return {"name": name, "description": description, "columns": cols,
            "partitions": [partition(name, f"SELECT {', '.join(selected)} FROM reporting.{quote(view)}")]}


def measurement(table, name, expression, folder, fmt=NUMBER, description=None):
    m = {"name": name, "expression": expression, "formatString": fmt,
         "displayFolder": folder}
    if description:
        m["description"] = description
    table.setdefault("measures", []).append(m)


def add_measures(tables):
    t = {v["name"]: v for v in tables}
    def m(table, name, expression, folder, fmt=NUMBER, description=None):
        measurement(t[table], name, expression, folder, fmt, description)
    def total(table, name, col, folder, fmt=NUMBER):
        m(table,name,f"SUM('{table}'[{col}])",folder,fmt)
    def count(table,name,folder,col=None):
        e = f"DISTINCTCOUNT('{table}'[{col}])" if col else f"COUNTROWS('{table}')"
        m(table,name,e,folder,INTEGER)
    def ratio(table,name,a,b,folder):
        m(table,name,f"DIVIDE([{a}], [{b}])",folder,PERCENT)
    def unit_total(table,name,col,folder):
        m(table,name,f"IF(HASONEVALUE('{table}'[UnitOfMeasure]), SUM('{table}'[{col}]))",
          folder,NUMBER,"Blank across mixed units of measure.")
    def cutoff_count(table,name,actual,folder,on_time=False):
        extra = f", '{table}'[IsOnTime] = TRUE()" if on_time else ""
        m(table,name,f"VAR Cutoff = [Reporting Cutoff Key] RETURN CALCULATE(COUNTROWS('{table}'), '{table}'[IsDelivered] = TRUE(), '{table}'[{actual}] > 0, '{table}'[{actual}] <= Cutoff{extra})",folder,INTEGER)

    m("Reporting Context","Reporting Cutoff Key","MAX('Reporting Context'[AsOfDateKey])","Context",INTEGER)
    m("Reporting Context","Reporting Cutoff Date","MAX('Reporting Context'[AsOfDate])","Context","yyyy-MM-dd")

    # Procurement: supplier delivery metrics use completed deliveries at the cutoff.
    count("PurchaseOrder","Purchase Orders","Procurement","PurchaseOrderID")
    total("PurchaseOrder","Procurement Value LKR","PurchaseAmountLKR","Procurement",MONEY)
    for n,c in [("PO Ordered Quantity","OrderedQuantity"),("PO Received Quantity","ReceivedQuantity"),
                ("PO Accepted Quantity","AcceptedQuantity"),("PO Outstanding Quantity","OutstandingQuantity")]:
        unit_total("PurchaseOrder",n,c,"Procurement")
    ratio("PurchaseOrder","PO Receipt Fulfillment %","PO Received Quantity","PO Ordered Quantity","Procurement")
    count("GoodsReceipt","Receipt Items","Receipts")
    total("GoodsReceipt","Received Value LKR","ReceivedValueLKR","Receipts",MONEY)
    unit_total("GoodsReceipt","GRN Received Quantity","ReceivedQuantity","Receipts")
    unit_total("GoodsReceipt","GRN Accepted Quantity","AcceptedQuantity","Receipts")
    unit_total("GoodsReceipt","GRN Rejected Quantity","RejectedQuantity","Receipts")
    ratio("GoodsReceipt","GRN Rejection %","GRN Rejected Quantity","GRN Received Quantity","Receipts")
    count("InboundDelivery","Inbound Deliveries","Supplier Delivery")
    cutoff_count("InboundDelivery","Completed Inbound Deliveries","ActualDeliveryDateKey","Supplier Delivery")
    cutoff_count("InboundDelivery","On Time Inbound Deliveries","ActualDeliveryDateKey","Supplier Delivery",True)
    ratio("InboundDelivery","Supplier On Time %","On Time Inbound Deliveries","Completed Inbound Deliveries","Supplier Delivery")
    m("InboundDelivery","Average Supplier Lead Time Days",
      "VAR Cutoff = [Reporting Cutoff Key] RETURN CALCULATE(AVERAGE('InboundDelivery'[DeliveryLeadTimeDays]), 'InboundDelivery'[IsDelivered] = TRUE(), 'InboundDelivery'[ActualDeliveryDateKey] > 0, 'InboundDelivery'[ActualDeliveryDateKey] <= Cutoff)","Supplier Delivery")
    m("InboundDelivery","Inbound Deliveries by Actual Date",
      "CALCULATE([Completed Inbound Deliveries], USERELATIONSHIP('InboundDelivery'[ActualDeliveryDateKey], 'Calendar'[DateKey]))","Date Roles",INTEGER)

    # Inventory: select the common latest snapshot at/before selected calendar end.
    m("InventorySnapshot","Latest Snapshot Key",
      "VAR Cutoff = MIN(MAX('Calendar'[DateKey]), [Reporting Cutoff Key]) "
      "RETURN IF(MIN('Calendar'[DateKey]) <= [Reporting Cutoff Key], "
      "CALCULATE(MAX('InventorySnapshot'[SnapshotDateKey]), REMOVEFILTERS('InventorySnapshot'), REMOVEFILTERS('Calendar'), 'InventorySnapshot'[SnapshotDateKey] <= Cutoff))",
      "Balances",INTEGER,"Common snapshot date, not a sum of stock across dates.")
    def snapshot(name,expr,fmt=NUMBER):
        m("InventorySnapshot",name,"VAR LastSnapshot = [Latest Snapshot Key] RETURN "
          f"IF(NOT ISBLANK(LastSnapshot), CALCULATE({expr}, REMOVEFILTERS('Calendar'), 'InventorySnapshot'[SnapshotDateKey] = LastSnapshot))",
          "Balances",fmt)
    snapshot("Inventory Value LKR","SUM('InventorySnapshot'[InventoryValueLKR])",MONEY)
    snapshot("Inventory Positions","COUNTROWS('InventorySnapshot')",INTEGER)
    snapshot("Zero Stock Positions","CALCULATE(COUNTROWS('InventorySnapshot'), 'InventorySnapshot'[StockQuantity] = 0)",INTEGER)
    snapshot("Stock Quantity","IF(HASONEVALUE('InventorySnapshot'[UnitOfMeasure]), SUM('InventorySnapshot'[StockQuantity]))")
    count("InventoryMovement","Inventory Movements","Movements")
    m("InventoryMovement","Inventory Inflow Value LKR","CALCULATE(SUM('InventoryMovement'[MovementValueLKR]), 'InventoryMovement'[Direction] = \"IN\")","Movements",MONEY)
    m("InventoryMovement","Inventory Outflow Value LKR","CALCULATE(SUM('InventoryMovement'[MovementValueLKR]), 'InventoryMovement'[Direction] = \"OUT\")","Movements",MONEY)
    count("Inventory Replenishment","Inventory Policies at Cutoff","Replenishment")
    m("Inventory Replenishment","Reorder Positions","CALCULATE(COUNTROWS('Inventory Replenishment'), 'Inventory Replenishment'[ReplenishmentStatus] = \"Reorder\")","Replenishment",INTEGER)
    unit_total("Inventory Replenishment","Recommended Reorder Quantity","RecommendedOrderQuantity","Replenishment")
    total("MaterialConsumption","Material Consumption Cost LKR","ConsumptionCostLKR","Material Consumption",MONEY)
    unit_total("MaterialConsumption","Consumed Quantity","ConsumedQuantity","Material Consumption")

    # Production, quality and time-weighted OEE.
    count("ProductionPlan","Production Plans","Planning")
    total("ProductionPlan","Plan Quantity","PlannedQuantity","Planning",INTEGER)
    count("ProductionOrder","Production Orders","Output")
    for n,c in [("Planned Production","PlannedQuantity"),("Produced Units","ProducedQuantity"),
                ("Accepted Units","AcceptedQuantity"),("Rejected Units","RejectedQuantity")]:
        total("ProductionOrder",n,c,"Output",INTEGER)
    ratio("ProductionOrder","Plan Attainment %","Produced Units","Planned Production","Output")
    ratio("ProductionOrder","Rejection %","Rejected Units","Produced Units","Output")
    for n,c in [("Production Cost LKR","TotalProductionCostLKR"),("Production Material Cost LKR","MaterialCostLKR"),
                ("Production Labour Cost LKR","LabourCostLKR"),("Production Overhead Cost LKR","OverheadCostLKR"),
                ("Production Loss LKR","ProductionLossLKR")]:
        total("ProductionOrder",n,c,"Cost",MONEY)
    m("ProductionOrder","Cost per Good Unit LKR","DIVIDE([Production Cost LKR], [Accepted Units])","Cost",MONEY)
    for n,c in [("OEE Planned Minutes","PlannedMinutes"),("Operating Minutes","OperatingMinutes"),
                ("Downtime Minutes","DowntimeMinutes"),("Idle Minutes","IdleMinutes")]:
        total("ProductionOperation",n,c,"OEE")
    m("ProductionOperation","Ideal Production Minutes","SUMX('ProductionOperation', 'ProductionOperation'[IdealCycleTimeMinutes] * 'ProductionOperation'[ProducedQuantity])","OEE")
    m("ProductionOperation","Productive Ideal Minutes","SUMX('ProductionOperation', 'ProductionOperation'[IdealCycleTimeMinutes] * 'ProductionOperation'[AcceptedQuantity])","OEE")
    ratio("ProductionOperation","Availability %","Operating Minutes","OEE Planned Minutes","OEE")
    ratio("ProductionOperation","Performance %","Ideal Production Minutes","Operating Minutes","OEE")
    ratio("ProductionOperation","Time Weighted Quality %","Productive Ideal Minutes","Ideal Production Minutes","OEE")
    m("ProductionOperation","Unit Quality %","DIVIDE(SUM('ProductionOperation'[AcceptedQuantity]), SUM('ProductionOperation'[ProducedQuantity]))","OEE",PERCENT)
    ratio("ProductionOperation","OEE %","Productive Ideal Minutes","OEE Planned Minutes","OEE")
    count("QualityInspection","Quality Inspections","Quality")
    unit_total("QualityInspection","Inspected Quantity","InspectedQuantity","Quality")
    unit_total("QualityInspection","Inspection Rejected Quantity","RejectedQuantity","Quality")
    ratio("QualityInspection","Inspection Rejection %","Inspection Rejected Quantity","Inspected Quantity","Quality")
    count("QualityDefect","Defect Records","Defects")
    unit_total("QualityDefect","Defect Quantity","DefectQuantity","Defects")
    m("QualityDefect","Defect Share %","DIVIDE([Defect Quantity], CALCULATE([Defect Quantity], REMOVEFILTERS('DefectCategory')))","Defects",PERCENT)

    # Sales/invoices by product and customer; order-level OTIF is separate.
    count("SalesOrder","Sales Orders","Demand","SalesOrderID")
    for n,c in [("Ordered Units","OrderedQuantity"),("Dispatched Units","DispatchedQuantity"),
                ("Delivered Units","DeliveredQuantity"),("Outstanding Units","OutstandingQuantity")]:
        total("SalesOrder",n,c,"Demand",INTEGER)
    total("SalesOrder","Order Value LKR","OrderAmountLKR","Demand",MONEY)
    ratio("SalesOrder","Dispatch Fulfillment %","Dispatched Units","Ordered Units","Demand")
    ratio("SalesOrder","Delivery Fulfillment %","Delivered Units","Ordered Units","Demand")
    m("SalesOrder","In Transit Units","[Dispatched Units] - [Delivered Units]","Demand",INTEGER)
    m("SalesOrder","Undelivered Units","[Ordered Units] - [Delivered Units]","Demand",INTEGER)
    m("SalesOrder","Average Order Value LKR","DIVIDE([Order Value LKR], [Sales Orders])","Demand",MONEY)
    count("OutboundDelivery","Outbound Deliveries","Dispatch","OutboundDeliveryID")
    total("OutboundDelivery","Outbound Dispatched Units","DispatchedQuantity","Dispatch",INTEGER)
    count("SalesInvoice","Invoice Count","Revenue")
    total("SalesInvoice","Invoiced Units","InvoicedQuantity","Revenue",INTEGER)
    for n,c in [("Revenue LKR","RevenueLKR"),("COGS LKR","COGSLKR"),("Gross Profit LKR","GrossProfitLKR")]:
        total("SalesInvoice",n,c,"Revenue",MONEY)
    ratio("SalesInvoice","Gross Margin %","Gross Profit LKR","Revenue LKR","Revenue")
    # Guard order-grain OTIF when sliced by unsupported dimensions.
    guard = "ISFILTERED('Product') || ISFILTERED('Factory') || ISFILTERED('Warehouse') || ISFILTERED('Currency') || ISFILTERED('SalesOrder')"
    m("Order Fulfillment","OTIF Eligible Orders",f"IF(NOT ({guard}), CALCULATE(COUNTROWS('Order Fulfillment'), 'Order Fulfillment'[OTIFStatus] IN {{\"Pass\",\"Fail\"}}))","OTIF",INTEGER)
    m("Order Fulfillment","OTIF Passed Orders",f"IF(NOT ({guard}), CALCULATE(COUNTROWS('Order Fulfillment'), 'Order Fulfillment'[OTIFStatus] = \"Pass\"))","OTIF",INTEGER)
    ratio("Order Fulfillment","OTIF %","OTIF Passed Orders","OTIF Eligible Orders","OTIF")
    m("Order Fulfillment","Overdue Units",f"IF(NOT ({guard}), SUM('Order Fulfillment'[OverdueQuantity]))","OTIF",INTEGER)
    count("Shipment","Shipments","Logistics")
    cutoff_count("Shipment","Completed Shipments","ActualArrivalDateKey","Logistics")
    cutoff_count("Shipment","On Time Shipments","ActualArrivalDateKey","Logistics",True)
    ratio("Shipment","Shipment On Time %","On Time Shipments","Completed Shipments","Logistics")
    total("Shipment","Freight Cost LKR","FreightCostLKR","Logistics",MONEY)
    m("Shipment","Average Freight LKR","DIVIDE([Freight Cost LKR], [Shipments])","Logistics",MONEY)
    m("Shipment","Average Delivery Lead Time Days",
      "VAR Cutoff = [Reporting Cutoff Key] RETURN CALCULATE(AVERAGE('Shipment'[ShipmentLeadTimeDays]), 'Shipment'[IsDelivered] = TRUE(), 'Shipment'[ActualArrivalDateKey] > 0, 'Shipment'[ActualArrivalDateKey] <= Cutoff)","Logistics")
    m("Shipment","Shipments by Arrival Date","CALCULATE([Completed Shipments], USERELATIONSHIP('Shipment'[ActualArrivalDateKey], 'Calendar'[DateKey]))","Date Roles",INTEGER)

    # Finance: protect cross-fact measures against nonconformed slices.
    total("DepartmentBudget","Budget LKR","BudgetAmountLKR","Budget",MONEY)
    total("OperatingExpense","Operating Expense LKR","ExpenseAmountLKR","Budget",MONEY)
    m("OperatingExpense","Budget Variance LKR","[Operating Expense LKR] - [Budget LKR]","Budget",MONEY)
    ratio("OperatingExpense","Budget Utilization %","Operating Expense LKR","Budget LKR","Budget")
    ratio("OperatingExpense","Budget Variance %","Budget Variance LKR","Budget LKR","Budget")
    unsupported = [name for name in t if name not in {"Calendar","Factory","Reporting Context"}]
    guard = " || ".join(f"ISFILTERED('{name}')" for name in unsupported)
    m("SalesInvoice","Operating Profit LKR",
      f"IF(NOT ({guard}), [Gross Profit LKR] - [Freight Cost LKR] - [Operating Expense LKR] - [Production Loss LKR])",
      "Enterprise Finance",MONEY,"Uses only Calendar and Factory as conformed reporting dimensions.")
    ratio("SalesInvoice","Operating Margin %","Operating Profit LKR","Revenue LKR","Enterprise Finance")
    # Time intelligence uses a real calendar, with report months beyond cutoff returning blank.
    for name,base in [("Revenue","Revenue LKR"),("Gross Profit","Gross Profit LKR"),("Operating Profit","Operating Profit LKR")]:
        m("SalesInvoice",f"{name} YTD LKR",
          f"IF(NOT ISBLANK([{base}]), CALCULATE([{base}], DATESYTD('Calendar'[FullDate])))",
          "Time Intelligence",MONEY)
        m("SalesInvoice",f"{name} Prior Year LKR",
          f"CALCULATE([{base}], SAMEPERIODLASTYEAR('Calendar'[FullDate]))","Time Intelligence",MONEY)
        m("SalesInvoice",f"{name} YoY %",
          f"VAR Prior = [{name} Prior Year LKR] RETURN IF(NOT ISBLANK([{base}]), DIVIDE([{base}] - Prior, Prior))",
          "Time Intelligence",PERCENT)
    m("SalesInvoice","Revenue Rolling 12 Months LKR",
      "VAR EndDate = MIN(MAX('Calendar'[FullDate]), [Reporting Cutoff Date]) RETURN IF(MIN('Calendar'[FullDate]) <= [Reporting Cutoff Date], CALCULATE([Revenue LKR], DATESINPERIOD('Calendar'[FullDate], EndDate, -12, MONTH)))",
      "Time Intelligence",MONEY)
    count("BillOfMaterials","BOM Components","Reference")
    count("SupplierMaterial","Supplier Material Relationships","Reference")
    count("ExchangeRate","FX Rate Records","Reference")
    m("ExchangeRate","Average FX Rate","IF(HASONEVALUE('Currency'[CurrencyCode]), AVERAGE('ExchangeRate'[ExchangeRate]))","Reference")


def build(contract, replace=False):
    definitions = {k:v for k,v in contract["warehouse_tables"].items() if k.split(".")[0] in {"dim","fact","ref"}}
    for schema,n in [("dim",17),("fact",18),("ref",3)]:
        if sum(k.startswith(schema+".") for k in definitions) != n:
            raise ValueError(f"Unexpected {schema} table coverage")
    tables = [physical_table(k,v) for k,v in sorted(definitions.items())]
    relationships = []
    for qualified,d in definitions.items():
        raw = qualified.split(".")[1]
        if qualified.startswith("dim."):
            continue
        for f in d["foreign_keys"]:
            if f["referenced_schema"] != "dim":
                continue
            col = f["column_name"]
            target = f["referenced_table"]
            active = True
            if target == "Date":
                target = "Calendar"
                active = col == PRIMARY_DATE[raw]
            elif raw == "ExchangeRate" and col == "BaseCurrencyKey":
                active = False
            relationships.append(relation(raw,col,target,f["referenced_column"],active))
    tables.append(view_table("Order Fulfillment", "vw_OrderFulfillment",
        {"SalesOrderID":"string","CustomerKey":"int64","OrderDateKey":"int64",
         "RequestedDeliveryDateKey":"int64","AsOfDateKey":"int64","OrderedQuantity":"int64",
         "DispatchedQuantity":"int64","DeliveredQuantity":"int64","OverdueQuantity":"int64",
         "OnTimeDeliveredQuantity":"int64","OTIFStatus":"string"}, set(),
        "One row per sales order. OTIF is evaluated at the reporting cutoff."))
    relationships += [relation("Order Fulfillment","CustomerKey","Customer","CustomerKey"),
                      relation("Order Fulfillment","OrderDateKey","Calendar","DateKey"),
                      relation("Order Fulfillment","RequestedDeliveryDateKey","Calendar","DateKey",False)]
    tables.append(view_table("Inventory Replenishment", "vw_InventoryReplenishment",
        {"PolicyID":"string","EffectiveDateKey":"int64","AsOfDateKey":"int64",
         "WarehouseKey":"int64","FactoryKey":"int64","MaterialKey":"int64",
         "PreferredSupplierKey":"int64","UnitOfMeasure":"string","RecommendedOrderQuantity":"decimal",
         "ReplenishmentStatus":"string","PolicyStatus":"string"},set(),
         "Latest policy and stock position as of the reporting cutoff."))
    relationships += [relation("Inventory Replenishment","AsOfDateKey","Calendar","DateKey"),
        relation("Inventory Replenishment","EffectiveDateKey","Calendar","DateKey",False),
        relation("Inventory Replenishment","WarehouseKey","Warehouse","WarehouseKey"),
        relation("Inventory Replenishment","FactoryKey","Factory","FactoryKey"),
        relation("Inventory Replenishment","MaterialKey","Material","MaterialKey"),
        relation("Inventory Replenishment","PreferredSupplierKey","Supplier","SupplierKey")]
    tables.append(view_table("Reporting Context","vw_ReportingContext",
        {"AsOfDateKey":"int64","AsOfDate":"dateTime"},set(),
        "Single row containing the warehouse observation cutoff. No relationships."))
    add_measures(tables)
    model = {"culture":"en-US","defaultMode":"import",
        "dataSources":[{"type":"provider","name":DATA_SOURCE,
            "connectionString":"Provider=MSOLEDBSQL;Data Source=localhost;Initial Catalog=IM_DW;Integrated Security=SSPI;",
            "impersonationMode":"impersonateServiceAccount"}],
        "tables":tables,
        "relationships":sorted(relationships,key=lambda r:r["name"])}
    db = {"name":DATABASE,"id":DATABASE,"compatibilityLevel":1600,
          "readWriteMode":"readWrite","model":model}
    if replace:
        return {"createOrReplace":{"object":{"database":DATABASE},"database":db}}
    return {"create":{"database":db}}


def validate(script):
    """Fail before deployment if a relationship, hierarchy or measure binding is invalid."""
    db = next(iter(script.values()))["database"]
    model = db["model"]
    tables = {t["name"]:t for t in model["tables"]}
    assert len(tables)==41==len(model["tables"])
    columns = {t:{c["name"] for c in v["columns"]} for t,v in tables.items()}
    for t,v in tables.items():
        assert len(columns[t])==len(v["columns"])
        for c in v["columns"]:
            assert "sortByColumn" not in c or c["sortByColumn"] in columns[t]
        for h in v.get("hierarchies",[]):
            assert all(level["column"] in columns[t] for level in h["levels"])
    active=set()
    names=set()
    for r in model["relationships"]:
        assert r["name"] not in names
        names.add(r["name"])
        assert r["fromColumn"] in columns[r["fromTable"]]
        assert r["toColumn"] in columns[r["toTable"]]
        assert r["fromCardinality"]=="many" and r["toCardinality"]=="one"
        assert r["crossFilteringBehavior"]=="oneDirection"
        if r["isActive"]:
            pair=(r["fromTable"],r["toTable"])
            assert pair not in active, f"Ambiguous pair {pair}"
            active.add(pair)
    measures = [m for v in tables.values() for m in v.get("measures",[])]
    measure_names={m["name"] for m in measures}
    assert len(measure_names)==len(measures)
    for m in measures:
        expression=m["expression"]
        for t,col in re.findall(r"'([^']+)'\[([^\]]+)\]",expression):
            assert t in columns and col in columns[t], (m["name"],t,col)
        unqualified=re.sub(r"'[^']+'\[[^\]]+\]","",expression)
        for name in re.findall(r"\[([^\]]+)\]",unqualified):
            assert name in measure_names,(m["name"],name)
    return {"tables":len(tables),"relationships":len(names),
            "active_relationships":len(active),"measures":len(measures),
            "hierarchies":sum(len(v.get("hierarchies",[])) for v in tables.values())}


DAX = '''// Run in an SSMS DAX query connected to IM_Semantic after processing.
EVALUATE
ROW(
    "Rows (orders)", [Sales Orders],
    "Revenue LKR", [Revenue LKR],
    "COGS LKR", [COGS LKR],
    "Gross Profit LKR", [Gross Profit LKR],
    "Freight LKR", [Freight Cost LKR],
    "Operating Expense LKR", [Operating Expense LKR],
    "Production Loss LKR", [Production Loss LKR],
    "Operating Profit LKR", [Operating Profit LKR],
    "OEE pct", [OEE %] * 100,
    "OTIF eligible", [OTIF Eligible Orders],
    "OTIF passed", [OTIF Passed Orders],
    "OTIF pct", [OTIF %] * 100,
    "Inventory Value LKR", [Inventory Value LKR],
    "Inventory Positions", [Inventory Positions],
    "Zero stock positions", [Zero Stock Positions]
)
EVALUATE
SUMMARIZECOLUMNS(
    'Calendar'[YearNumber],
    FILTER(ALL('Calendar'[YearNumber]), 'Calendar'[YearNumber] <= 2025),
    "Revenue LKR", [Revenue LKR],
    "Operating Profit LKR", [Operating Profit LKR],
    "Revenue YoY pct", [Revenue YoY %] * 100,
    "OEE pct", [OEE %] * 100,
    "OTIF pct", [OTIF %] * 100
)
ORDER BY 'Calendar'[YearNumber]
'''


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--contract",type=Path,default=CONTRACT)
    ap.add_argument("--output",type=Path,default=OUTPUT)
    ap.add_argument("--replace",action="store_true",
                    help="Generate explicit replacement script; use only to replace your own existing IM_Semantic model.")
    args=ap.parse_args()
    contract=json.loads(args.contract.read_text(encoding="utf-8-sig"))
    model=build(contract,args.replace)
    summary=validate(model)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"01_create_model.json").write_text(json.dumps(model,indent=2)+"\n",encoding="utf-8")
    (args.output/"02_process_model.json").write_text(json.dumps(
        {"refresh":{"type":"full","objects":[{"database":DATABASE}]}},indent=2)+"\n",encoding="utf-8")
    (args.output/"03_validate_model.dax").write_text(DAX,encoding="utf-8")
    print("IM_Semantic metadata generated")
    for k,v in summary.items():
        print(f"{k:22}: {v:,}")
    print("Files:",args.output.resolve())
    print("Metadata validation: PASS (SSAS deployment and DAX execution remain to be verified)")


if __name__=="__main__":
    main()
