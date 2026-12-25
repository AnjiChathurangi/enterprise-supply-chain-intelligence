"""License-free SQL Server to Excel-compatible operational report.

Generate on the Windows machine that hosts IM_DW:
    python -m src.reporting.excel_report
Dependencies: existing pyodbc + XlsxWriter. No Office/COM dependency.
The workbook contains refreshed snapshots, not live Excel data connections.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import tempfile
from decimal import Decimal
from pathlib import Path

import xlsxwriter

SQL = {
    'Monthly': """
WITH o AS (
 SELECT YearMonthKey,
        SUM(PlannedMinutes) AS PlannedMinutes,
        SUM(ProductiveIdealMinutes) AS ProductiveIdealMinutes
 FROM reporting.vw_ProductionOEEMonthly GROUP BY YearMonthKey
), s AS (
 SELECT OrderDateKey / 100 AS YearMonthKey,
        COUNT_BIG(*) AS SalesOrders,
        COUNT_BIG(CASE WHEN OTIFStatus IN ('Pass','Fail') THEN 1 END) AS OTIFEligibleOrders,
        COUNT_BIG(CASE WHEN OTIFStatus='Pass' THEN 1 END) AS OTIFPassedOrders,
        SUM(OverdueQuantity) AS OverdueUnits
 FROM reporting.vw_OrderFulfillment GROUP BY OrderDateKey / 100
)
SELECT f.YearMonthKey, f.YearMonthKey / 100 AS [Year],
       DATEFROMPARTS(f.YearMonthKey / 100, f.YearMonthKey % 100, 1) AS [Month],
       f.RevenueLKR, f.COGSLKR, f.GrossProfitLKR, f.FreightCostLKR,
       f.OperatingExpenseLKR, f.ProductionLossLKR, f.OperatingProfitLKR,
       o.PlannedMinutes, o.ProductiveIdealMinutes, s.SalesOrders,
       s.OTIFEligibleOrders, s.OTIFPassedOrders, s.OverdueUnits
FROM reporting.vw_MonthlyFinancials f
LEFT JOIN o ON o.YearMonthKey=f.YearMonthKey
LEFT JOIN s ON s.YearMonthKey=f.YearMonthKey
ORDER BY f.YearMonthKey
""",
    'Suppliers': """
WITH p AS (
 SELECT SupplierID, MAX(SupplierName) AS SupplierName,
        SUM(ProcurementValueLKR) AS ProcurementValueLKR
 FROM reporting.vw_ProcurementMonthly GROUP BY SupplierID
), d AS (
 SELECT s.SupplierID, SUM(i.CompletedDeliveries) AS CompletedDeliveries,
        SUM(i.OnTimeDeliveries) AS OnTimeDeliveries,
        SUM(i.TotalLeadTimeDays) AS TotalLeadTimeDays
 FROM reporting.vw_InboundDeliveryMonthly i
 JOIN dim.Supplier s ON s.SupplierKey=i.SupplierKey
 GROUP BY s.SupplierID
)
SELECT p.SupplierID, p.SupplierName, p.ProcurementValueLKR,
       COALESCE(d.CompletedDeliveries,0) AS CompletedDeliveries,
       COALESCE(d.OnTimeDeliveries,0) AS OnTimeDeliveries,
       CAST(1.0*d.OnTimeDeliveries/NULLIF(d.CompletedDeliveries,0) AS DECIMAL(18,8)) AS OnTimeRate,
       CAST(1.0*d.TotalLeadTimeDays/NULLIF(d.CompletedDeliveries,0) AS DECIMAL(18,3)) AS AvgLeadDays
FROM p LEFT JOIN d ON d.SupplierID=p.SupplierID
ORDER BY p.ProcurementValueLKR DESC, p.SupplierID
""",
    'Replenishment': """
SELECT PolicyID, WarehouseName, MaterialID, MaterialName, UnitOfMeasure,
       PreferredSupplierName, StockQuantity, OpenPurchaseQuantity,
       InventoryPositionQuantity, ReorderPoint, TargetStock,
       RecommendedOrderQuantity, ReplenishmentStatus
FROM reporting.vw_InventoryReplenishment
ORDER BY CASE WHEN ReplenishmentStatus='Reorder' THEN 0 ELSE 1 END,
         WarehouseName, MaterialID, PolicyID
""",
    'Controls': """
SELECT e.RevenueLKR, e.GrossProfitLKR, e.OperatingProfitLKR,
       e.OEEPct/100.0 AS OEE, e.OTIFPct/100.0 AS OTIF,
       e.SalesOrders, e.OverdueQuantity AS OverdueUnits,
       e.ProcurementValueLKR, e.InventoryValueLKR, e.InventoryPositions,
       (SELECT COUNT_BIG(*) FROM reporting.vw_InventoryReplenishment) AS ReplenishmentPolicies,
       (SELECT COUNT_BIG(*) FROM reporting.vw_InventoryReplenishment WHERE ReplenishmentStatus='Reorder') AS ReorderPositions,
       (SELECT COUNT_BIG(*) FROM reporting.vw_MonthlyFinancials) AS MonthlyRecords
FROM reporting.vw_ExecutiveKPIs e
""",
    "Stock": """
SELECT SnapshotDate, WarehouseName, ItemType, ItemID, ItemName, UnitOfMeasure,
       StockQuantity, InventoryValueLKR, CONVERT(INT,IsZeroStock) AS IsZeroStock
FROM reporting.vw_InventoryPosition
ORDER BY WarehouseName,ItemType,ItemID
""",
}

MONTHS = [y * 100 + m for y in (2023, 2024, 2025) for m in range(1, 13)]
TABLE_NAMES = {
    "Monthly":"tblMonthly", "Suppliers":"tblSuppliers",
    "Replenishment":"tblReplenishment", "Stock":"tblStock", "Controls":"tblControls",
}
MONEY = '#,##0.00;[Red](#,##0.00)'
INTEGER = '#,##0;[Red](#,##0)'
QTY = '#,##0.000;[Red](#,##0.000)'
PERCENT = '0.00%'
NUMERIC_MONTHLY = (
    "RevenueLKR","COGSLKR","GrossProfitLKR","FreightCostLKR",
    "OperatingExpenseLKR","ProductionLossLKR","OperatingProfitLKR",
    "PlannedMinutes","ProductiveIdealMinutes","SalesOrders",
    "OTIFEligibleOrders","OTIFPassedOrders","OverdueUnits",
)

def dec(x):
    if x is None:
        raise ValueError("Required numeric observation is missing")
    return Decimal(str(x))

def total(rows, name):
    return sum((dec(row[name]) for row in rows), Decimal(0))

def ratio(a, b):
    return None if b == 0 else a / b

def connect(server, database, driver):
    import pyodbc
    # Restrict trust-server-certificate exception to the local SQL Server.
    if server.lower() not in ("localhost", ".", "(local)", "127.0.0.1"):
        raise ValueError("This project is configured for local SQL Server only.")
    if database != "IM_DW":
        raise ValueError("Expected warehouse database IM_DW.")
    if driver not in pyodbc.drivers():
        raise RuntimeError(f"ODBC driver not installed: {driver}; installed: {pyodbc.drivers()}")
    return pyodbc.connect(
        f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};"
        "Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes;",
        timeout=15, autocommit=True,
    )

def fetch_warehouse(server="localhost", database="IM_DW", driver="ODBC Driver 17 for SQL Server"):
    con = connect(server, database, driver)
    try:
        con.timeout = 600
        data = {}
        for name, sql in SQL.items():
            print(f"Loading {name} from IM_DW...", flush=True)
            cursor = con.cursor()
            try:
                cursor.execute(sql)
                cols = [d[0] for d in cursor.description]
                data[name] = [dict(zip(cols, row)) for row in cursor.fetchall()]
            finally:
                cursor.close()
            print(f"{name:<15} {len(data[name]):>7,} records")
        return data
    finally:
        con.close()

def require_unique(rows, keys, name):
    values = [tuple(row[k] for k in keys) for row in rows]
    if len(values) != len(set(values)) or any(None in v for v in values):
        raise ValueError(f"{name}: missing or duplicate business key {keys}")

def validate_contract(data):
    if set(data) != set(TABLE_NAMES):
        raise ValueError("Source registry differs from workbook contract")
    if any(not v for v in data.values()):
        raise ValueError("One or more warehouse extracts are empty")
    month = data["Monthly"]
    if [r["YearMonthKey"] for r in month] != MONTHS:
        raise ValueError("Expected 36 distinct consecutive months (2023-01 through 2025-12)")
    for r in month:
        if r["Year"] != r["YearMonthKey"] // 100:
            raise ValueError("Inconsistent reporting year")
        expected = dt.date(r["Year"], r["YearMonthKey"] % 100, 1)
        actual = r["Month"].date() if isinstance(r["Month"], dt.datetime) else r["Month"]
        if actual != expected:
            raise ValueError("Inconsistent month-start date")
        for key in NUMERIC_MONTHLY:
            dec(r[key])
        if not 0 <= r["ProductiveIdealMinutes"] <= r["PlannedMinutes"]:
            raise ValueError("Monthly OEE numerator outside valid bounds")
        if not 0 <= r["OTIFPassedOrders"] <= r["OTIFEligibleOrders"] <= r["SalesOrders"]:
            raise ValueError("Monthly order fulfillment count hierarchy fails")
        if abs(dec(r["RevenueLKR"])-dec(r["COGSLKR"])-dec(r["GrossProfitLKR"])) > Decimal(".05"):
            raise ValueError("Monthly gross profit reconciliation fails")
        if abs(dec(r["GrossProfitLKR"])-dec(r["FreightCostLKR"])-dec(r["OperatingExpenseLKR"])-dec(r["ProductionLossLKR"])-dec(r["OperatingProfitLKR"])) > Decimal(".05"):
            raise ValueError("Monthly operating profit reconciliation fails")
    require_unique(data["Suppliers"], ("SupplierID",), "Suppliers")
    require_unique(data["Replenishment"], ("PolicyID",), "Replenishment")
    require_unique(data["Stock"], ("WarehouseName", "ItemType", "ItemID"), "Stock")
    if len({r["SnapshotDate"] for r in data["Stock"]}) != 1:
        raise ValueError("Stock extract must use one common snapshot date")
    if len(data["Controls"]) != 1:
        raise ValueError("Expected exactly one executive control row")

def metric_totals(rows):
    revenue = total(rows, "RevenueLKR")
    gross = revenue - total(rows, "COGSLKR")
    profit = gross - total(rows, "FreightCostLKR") - total(rows, "OperatingExpenseLKR") - total(rows,"ProductionLossLKR")
    return {
        "RevenueLKR": revenue, "GrossProfitLKR": gross, "OperatingProfitLKR":profit,
        "GrossMargin":ratio(gross,revenue),
        "OEE":ratio(total(rows,"ProductiveIdealMinutes"),total(rows,"PlannedMinutes")),
        "OTIF":ratio(total(rows,"OTIFPassedOrders"),total(rows,"OTIFEligibleOrders")),
        "SalesOrders":total(rows,"SalesOrders"), "OverdueUnits":total(rows,"OverdueUnits"),
    }

def audit_records(data):
    validate_contract(data)
    m=metric_totals(data["Monthly"])
    c=data["Controls"][0]
    rec=[
        ("Monthly records",len(data["Monthly"]),"MonthlyRecords",0),
        ("Revenue LKR",m["RevenueLKR"],"RevenueLKR",.05),
        ("Gross profit LKR",m["GrossProfitLKR"],"GrossProfitLKR",.05),
        ("Operating profit LKR",m["OperatingProfitLKR"],"OperatingProfitLKR",.05),
        ("Weighted OEE",m["OEE"],"OEE",.000001),
        ("Order OTIF",m["OTIF"],"OTIF",.000001),
        ("Sales orders",m["SalesOrders"],"SalesOrders",0),
        ("Overdue units",m["OverdueUnits"],"OverdueUnits",0),
        ("Supplier procurement LKR",total(data["Suppliers"],"ProcurementValueLKR"),"ProcurementValueLKR",.05),
        ("Replenishment policies",len(data["Replenishment"]),"ReplenishmentPolicies",0),
        ("Reorder positions",sum(r["ReplenishmentStatus"]=="Reorder" for r in data["Replenishment"]),"ReorderPositions",0),
        ("Inventory value LKR",total(data["Stock"],"InventoryValueLKR"),"InventoryValueLKR",.05),
        ("Inventory positions",len(data["Stock"]),"InventoryPositions",0),
    ]
    result=[]
    for label, actual, key, tol in rec:
        expected=c[key]
        ok=(actual is not None and expected is not None and abs(dec(actual)-dec(expected))<=dec(tol))
        result.append({"check":label,"actual":actual,"expected":expected,"source_column":key,"tolerance":tol,"status":"PASS" if ok else "FAIL"})
    return result

def value(x):
    if isinstance(x, Decimal):
        return float(x)
    return x

def write_cell(sheet,r,c,x,fmt=None):
    if x is None:
        sheet.write_blank(r,c,None,fmt)
    elif isinstance(x,(dt.date,dt.datetime)):
        sheet.write_datetime(r,c,x,fmt)
    else:
        sheet.write(r,c,value(x),fmt)

def sum_expr(col, selector="$C$4", year_col="Year"):
    return f'IF({selector}="All",SUM(tblMonthly[{col}]),SUMIFS(tblMonthly[{col}],tblMonthly[{year_col}],{selector}))'

def protect_paths(paths):
    for p in paths:
        if p.exists():
            raise FileExistsError(f"Output exists: {p}. Use another --output name or move the old generated files.")

def build_workbook(path, data, checks):
    """Write a workbook with real formulas, charts, editable selectors and cached results."""
    if not checks or any(c["status"]!="PASS" for c in checks):
        raise ValueError("Do not generate a certified workbook with failed warehouse checks.")
    path=Path(path)
    protect_paths([path])
    path.parent.mkdir(parents=True,exist_ok=True)
    book=xlsxwriter.Workbook(str(path),{"strings_to_formulas":False,"strings_to_urls":False,"use_future_functions":True,"default_date_format":"yyyy-mm-dd"})
    navy="#20354B"; teal="#0D9488"; gray="#64748B"; pale="#DBEAFE"
    base={"font_name":"Calibri","font_size":10,"valign":"vcenter"}
    fmt=lambda **kw: book.add_format({**base,**kw})
    title=fmt(bold=True,font_size=17,bg_color=navy,font_color="white")
    note=fmt(font_color=gray,text_wrap=True)
    head=fmt(bold=True,bg_color=teal,font_color="white",text_wrap=True)
    normal=fmt()
    money=fmt(num_format=MONEY)
    pct=fmt(num_format=PERCENT)
    integer=fmt(num_format=INTEGER)
    qty=fmt(num_format=QTY)
    date=fmt(num_format="mmm yyyy")
    full_date=fmt(num_format="yyyy-mm-dd")
    inp=fmt(bg_color=pale,bold=True)
    good=fmt(bg_color="#DCFCE7",font_color="#166534",bold=True)
    bad=fmt(bg_color="#FEE2E2",font_color="#991B1B",bold=True)
    sheets={s:book.add_worksheet(s) for s in ("Dashboard","Yearly Summary","Monthly","Suppliers","Replenishment","Stock","Controls","Audit")}
    for ws in sheets.values():
        ws.hide_gridlines(2)
        ws.set_column("A:A",2)
        ws.set_default_row(16)
    def heading(ws,text,sub,end=7):
        ws.merge_range(1,1,1,end,text,title); ws.set_row(1,31)
        ws.merge_range(2,1,2,end,sub,note); ws.set_row(2,27)
    for name, rows in data.items():
        ws=sheets[name]; headers=list(rows[0])
        heading(ws,name+" | warehouse data","Source: localhost / IM_DW; read-only snapshot. Rebuild with Python to refresh.",max(5,min(len(headers),9)))
        formats={}
        for j,key in enumerate(headers):
            if key.endswith("LKR"): cf=money
            elif key in {"OnTimeRate","OEE","OTIF"}: cf=pct
            elif key=="Month":cf=date
            elif key=="SnapshotDate":cf=full_date
            elif ("Quantity" in key and key!="OverdueQuantity") or "Minutes" in key or key=="AvgLeadDays" or key in {"ReorderPoint","TargetStock"}:cf=qty
            elif isinstance(rows[0][key],(int,Decimal,float)) and key not in {"YearMonthKey","Year"}:cf=integer
            else:cf=normal
            formats[key]=cf
            width=min(36,max(13,len(key)+3,max(len(str(r[key] or "")) for r in rows)+1))
            if key.endswith("LKR"):width=max(width,20)
            ws.set_column(j+1,j+1,width,cf)
        ws.add_table(4,1,4+len(rows),len(headers),{"name":TABLE_NAMES[name],"style":"Table Style Medium 2","columns":[{"header":k} for k in headers]})
        for i,row in enumerate(rows,5):
            for j,key in enumerate(headers,1):write_cell(ws,i,j,row[key],formats[key])
        ws.freeze_panes(5,1)

    # Source tables on supplier/replenishment tabs retain their own valid unit/grain.
    ss=sheets["Suppliers"]; sc=list(data["Suppliers"][0]).index("OnTimeRate")+1
    ss.conditional_format(5,sc,4+len(data["Suppliers"]),sc,{"type":"cell","criteria":"<","value":.85,"format":bad})
    rr=sheets["Replenishment"]; rc=list(data["Replenishment"][0]).index("ReplenishmentStatus")+1
    rr.conditional_format(5,rc,4+len(data["Replenishment"]),rc,{"type":"text","criteria":"containing","value":"Reorder","format":bad})

    dash=sheets["Dashboard"]
    heading(dash,"IM APPAREL MANUFACTURING | Operational report","2023–2025 | Historical simulation | Change year to update KPI block; rebuild to refresh SQL snapshot.",14)
    dash.set_column("B:B",41); dash.set_column("C:C",32); dash.set_column("D:D",3); dash.set_column("E:O",10)
    dash.write("B4","Reporting year",normal); dash.write("C4","All",inp)
    dash.data_validation("C4",{"validate":"list","source":["All","2023","2024","2025"],"error_message":"Select a reporting year."})
    dash.write_row("B6",["Selected-period KPI","Value"],head)
    metrics=metric_totals(data["Monthly"])
    for row,label,key,cf in [(7,"Revenue (LKR)","RevenueLKR",money),(8,"Gross profit (LKR)","GrossProfitLKR",money),(9,"Operating profit (LKR)","OperatingProfitLKR",money),
                           (10,"Gross margin","GrossMargin",pct),(11,"Weighted OEE","OEE",pct),(12,"Order OTIF","OTIF",pct),
                           (13,"Sales orders","SalesOrders",integer),(14,"Overdue units","OverdueUnits",integer)]:
        dash.write(f"B{row}",label,normal)
        if key=="GrossMargin": n,d="GrossProfitLKR","RevenueLKR"
        elif key=="OEE":n,d="ProductiveIdealMinutes","PlannedMinutes"
        elif key=="OTIF":n,d="OTIFPassedOrders","OTIFEligibleOrders"
        else:n=d=None
        form=f'=IF(({sum_expr(d)})=0,"",({sum_expr(n)})/({sum_expr(d)}))' if d else "="+sum_expr(key)
        dash.write_formula(f"C{row}",form,cf,value(metrics[key]) if metrics[key] is not None else "")
    dash.write_row("B16",["Fixed-cutoff / all-period indicators","Value"],head)
    fixed=[
        (17,"Inventory value (LKR)","=SUM(tblStock[InventoryValueLKR])",total(data["Stock"],"InventoryValueLKR"),money),
        (18,"Reorder positions",'=COUNTIF(tblReplenishment[ReplenishmentStatus],"Reorder")',sum(r["ReplenishmentStatus"]=="Reorder" for r in data["Replenishment"]),integer),
        (19,"All-period supplier spend (LKR)","=SUM(tblSuppliers[ProcurementValueLKR])",total(data["Suppliers"],"ProcurementValueLKR"),money),
        (20,"Suppliers below 85% on-time",'=COUNTIFS(tblSuppliers[CompletedDeliveries],">0",tblSuppliers[OnTimeRate],"<0.85")',sum(r["CompletedDeliveries"]>0 and r["OnTimeRate"] is not None and dec(r["OnTimeRate"])<Decimal(".85") for r in data["Suppliers"]),integer),
    ]
    for row,label,f,v,cf in fixed:dash.write(f"B{row}",label,normal);dash.write_formula(f"C{row}",f,cf,value(v))
    dash.write_row("B22",["Replenishment policy lookup","Result"],head)
    first=data["Replenishment"][0]
    dash.write("B23","Policy ID (editable)",normal);write_cell(dash,22,2,first["PolicyID"],inp)
    for row,key,label in [(24,"MaterialName","Material"),(25,"UnitOfMeasure","Quantity unit"),(26,"ReplenishmentStatus","Status"),(27,"RecommendedOrderQuantity","Recommended quantity")]:
        dash.write(f"B{row}",label,normal)
        # XLOOKUP is explicit; the compatible INDEX/MATCH lookup is shown in C29.
        form=f'=XLOOKUP($C$23,tblReplenishment[PolicyID],tblReplenishment[{key}],"Not found")'
        cached=first[key]
        if row==27:
            form='=IF(OR(C26="Missing Snapshot",C26="Stale Snapshot",C26="Not found"),"",XLOOKUP($C$23,tblReplenishment[PolicyID],tblReplenishment[RecommendedOrderQuantity],"Not found"))'
            if first["ReplenishmentStatus"] in {"Missing Snapshot","Stale Snapshot"}:cached=""
        dash.write_formula(f"C{row}",form,qty if row==27 else normal,value(cached) if cached is not None else "")
    dash.write("B29","Material lookup (INDEX/MATCH)",normal)
    dash.write_formula("C29",'=IFERROR(INDEX(tblReplenishment[MaterialName],MATCH($C$23,tblReplenishment[PolicyID],0)),"Not found")',normal,first["MaterialName"])
    dash.merge_range("B31:O31","Trend displays all 36 months. Fixed-cutoff indicators do not change with selected reporting year.",note)
    dash.merge_range("B32:O32","Workbook snapshots are regenerated through Python; the source data is synthetic.",note)
    dash.set_row(30,28);dash.set_row(31,28)
    dash.set_landscape();dash.fit_to_pages(1,1);dash.print_area("B2:O32")
    chart=book.add_chart({"type":"line"})
    headers=list(data["Monthly"][0]); end=4+len(data["Monthly"])
    for key,color in [("RevenueLKR",teal),("OperatingProfitLKR",navy)]:
        chart.add_series({"name":key,"categories":["Monthly",5,headers.index("Month")+1,end,headers.index("Month")+1],
                          "values":["Monthly",5,headers.index(key)+1,end,headers.index(key)+1],"line":{"color":color,"width":2.3}})
    chart.set_title({"name":"Monthly revenue and operating profit (LKR)"})
    chart.set_x_axis({"date_axis":True,"num_format":"mmm yy","major_unit":3,"major_unit_type":"months"})
    chart.set_y_axis({"num_format":"0,,\" M\"","name":"LKR millions"})
    chart.set_legend({"position":"bottom"});chart.set_size({"width":750,"height":410});dash.insert_chart("E5",chart)

    annual=sheets["Yearly Summary"]
    heading(annual,"Annual performance | formula-based summary","Ratios use weighted numerator/denominator totals. This is not a native PivotTable.",8)
    labels=["Year","Revenue LKR","Gross Profit LKR","Operating Profit LKR","Gross Margin","OEE","OTIF","Sales Orders"]
    annual.write_row("B5",labels,head)
    annual.set_column("B:B",13);annual.set_column("C:E",22);annual.set_column("F:I",16)
    keys=["RevenueLKR","GrossProfitLKR","OperatingProfitLKR","GrossMargin","OEE","OTIF","SalesOrders"]
    for r,year in enumerate((2023,2024,2025,"All"),6):
        annual.write(f"B{r}",year,normal)
        sums=lambda col: sum_expr(col,f"$B{r}")
        mt=metric_totals(data["Monthly"] if year=="All" else [x for x in data["Monthly"] if x["Year"]==year])
        for i,key in enumerate(keys,2):
            if key=="GrossMargin":n,d="GrossProfitLKR","RevenueLKR"
            elif key=="OEE":n,d="ProductiveIdealMinutes","PlannedMinutes"
            elif key=="OTIF":n,d="OTIFPassedOrders","OTIFEligibleOrders"
            else:n=d=None
            f=f'=IF(({sums(d)})=0,"",({sums(n)})/({sums(d)}))' if d else "="+sums(key)
            annual.write_formula(r-1,i,f,pct if d else integer if key=="SalesOrders" else money,value(mt[key]) if mt[key] is not None else "")
    annual.freeze_panes(5,2)

    audit=sheets["Audit"]
    heading(audit,"Warehouse reconciliation | all periods","Excel formulas independently recalculate the same checks as Python. All 13 must pass.",5)
    audit.write_row("B5",["Metric","Excel result","SQL control","Status"],head)
    audit.set_column("B:B",39);audit.set_column("C:D",23);audit.set_column("E:E",15)
    af=[
        "=ROWS(tblMonthly[YearMonthKey])",
        "=SUM(tblMonthly[RevenueLKR])",
        "=SUM(tblMonthly[RevenueLKR])-SUM(tblMonthly[COGSLKR])",
        "=SUM(tblMonthly[RevenueLKR])-SUM(tblMonthly[COGSLKR])-SUM(tblMonthly[FreightCostLKR])-SUM(tblMonthly[OperatingExpenseLKR])-SUM(tblMonthly[ProductionLossLKR])",
        '=IF(SUM(tblMonthly[PlannedMinutes])=0,"",SUM(tblMonthly[ProductiveIdealMinutes])/SUM(tblMonthly[PlannedMinutes]))',
        '=IF(SUM(tblMonthly[OTIFEligibleOrders])=0,"",SUM(tblMonthly[OTIFPassedOrders])/SUM(tblMonthly[OTIFEligibleOrders]))',
        "=SUM(tblMonthly[SalesOrders])","=SUM(tblMonthly[OverdueUnits])","=SUM(tblSuppliers[ProcurementValueLKR])",
        "=ROWS(tblReplenishment[PolicyID])",'=COUNTIF(tblReplenishment[ReplenishmentStatus],"Reorder")',
        "=SUM(tblStock[InventoryValueLKR])","=ROWS(tblStock[ItemID])",
    ]
    for r,(check,f) in enumerate(zip(checks,af),6):
        cf=pct if r in (10,11) else money if r in (7,8,9,14,17) else integer
        audit.write(f"B{r}",check["check"],normal)
        audit.write_formula(f"C{r}",f,cf,value(check["actual"]))
        audit.write_formula(f"D{r}",f'=INDEX(tblControls[{check["source_column"]}],1)',cf,value(check["expected"]))
        audit.write_formula(f"E{r}",f'=IF(AND(ISNUMBER(C{r}),ISNUMBER(D{r})),IF(ABS(C{r}-D{r})<={check["tolerance"]},"PASS","FAIL"),"FAIL")',normal,check["status"])
    last=5+len(checks);summary=last+2
    audit.write(f"B{summary}","Overall",head)
    audit.write_formula(f"E{summary}",f'=IF(COUNTIF(E6:E{last},"PASS")=ROWS(E6:E{last}),"PASS","FAIL")',head,"PASS")
    audit.conditional_format(f"E6:E{summary}",{"type":"text","criteria":"containing","value":"PASS","format":good})
    audit.conditional_format(f"E6:E{summary}",{"type":"text","criteria":"containing","value":"FAIL","format":bad})
    dash.activate()
    book.close()

def export_html(path, data, checks):
    m=metric_totals(data["Monthly"]);esc=html.escape
    lines=[]
    for key,label in [("RevenueLKR","Revenue (LKR)"),("GrossProfitLKR","Gross profit (LKR)"),("OperatingProfitLKR","Operating profit (LKR)"),("GrossMargin","Gross margin"),("OEE","Weighted OEE"),("OTIF","Order OTIF"),("SalesOrders","Sales orders"),("OverdueUnits","Overdue units")]:
        x=m[key]
        rendered="N/A" if x is None else f"{x*100:.2f}%" if key in ("GrossMargin","OEE","OTIF") else f"{x:,.0f}" if key in ("SalesOrders","OverdueUnits") else f"{x:,.2f}"
        lines.append(f"<tr><th>{esc(label)}</th><td>{esc(rendered)}</td></tr>")
    audit="".join(f"<tr><th>{esc(c['check'])}</th><td>{esc(c['status'])}</td></tr>" for c in checks)
    Path(path).write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>IM Operational Reporting</title><style>body{{font-family:system-ui,sans-serif;background:#edf2f7;color:#20354b;max-width:840px;margin:32px auto;padding:0 20px}}h1{{background:#20354b;color:white;padding:20px}}table{{width:100%;border-collapse:collapse;background:white}}th,td{{text-align:left;padding:10px;border-bottom:1px solid #dbe3ea}}td{{text-align:right}}h2{{color:#0d6863}}@media print{{body{{background:white}}}}</style></head><body>
<h1>IM Apparel Manufacturing</h1><p>Operational reporting | 2023–2025 | Synthetic warehouse snapshot</p>
<h2>Executive metrics</h2><table>{''.join(lines)}</table><h2>SQL reconciliation</h2><table>{audit}</table>
<p>Read-only export; refresh by rerunning the Python report generator. No live SQL connection is embedded.</p></body></html>""",encoding="utf-8")

def generate(output, data):
    output=Path(output)
    if output.suffix.lower()!=".xlsx":
        raise ValueError("Expected .xlsx output path")
    csv_path=output.with_name(output.stem+"_audit.csv")
    html_path=output.with_name(output.stem+"_dashboard.html")
    protect_paths([output,csv_path,html_path])
    checks=audit_records(data)
    for c in checks:print(f"{c['check']:<29} {c['status']:>4}")
    failures=[c for c in checks if c["status"]!="PASS"]
    if failures:
        raise RuntimeError(f"Reconciliation failed: {failures}")
    output.parent.mkdir(parents=True,exist_ok=True)
    # Build into an isolated temporary directory first; no misleading partial reports.
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        p=Path(tmp)
        build_workbook(p/output.name,data,checks)
        with (p/csv_path.name).open("w",newline="",encoding="utf-8") as file:
            w=csv.DictWriter(file,fieldnames=list(checks[0]));w.writeheader();w.writerows(checks)
        export_html(p/html_path.name,data,checks)
        protect_paths([output,csv_path,html_path])
        for target in (output,csv_path,html_path):
            (p/target.name).rename(target)
    return output,csv_path,html_path

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server",default="localhost")
    parser.add_argument("--database",default="IM_DW")
    parser.add_argument("--driver",default="ODBC Driver 17 for SQL Server")
    parser.add_argument("--output",default="reports/excel/IM_Operational_Reporting.xlsx")
    args=parser.parse_args()
    output=Path(args.output)
    protect_paths([output,output.with_name(output.stem+"_audit.csv"),output.with_name(output.stem+"_dashboard.html")])
    data=fetch_warehouse(args.server,args.database,args.driver)
    for path in generate(output,data):print("Saved:",path)
    print("EXCEL RECONCILIATION: PASS (13 checks)")

if __name__=="__main__":
    main()
