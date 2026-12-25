"""Create a public-safe monthly Tableau extract and a parameterized RDL report.

Uses the validated Phase 11 warehouse query, not a second ERP pipeline.
Run locally: python -m src.reporting.phase12_reports
"""
from __future__ import annotations
import argparse
import csv
import datetime as dt
import io
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

from src.reporting.excel_report import SQL, MONTHS, connect, dec, metric_totals

NS = "http://schemas.microsoft.com/sqlserver/reporting/2016/01/reportdefinition"
RD = "http://schemas.microsoft.com/SQLServer/reporting/reportdesigner"
ET.register_namespace("", NS)
ET.register_namespace("rd", RD)

# Explicit whitelist: only enterprise-month aggregate fields; no business identifiers.
FIELDS = (
    "YearMonthKey", "Year", "Month", "RevenueLKR", "COGSLKR", "GrossProfitLKR",
    "FreightCostLKR", "OperatingExpenseLKR", "ProductionLossLKR", "OperatingProfitLKR",
    "PlannedMinutes", "ProductiveIdealMinutes", "SalesOrders", "OTIFEligibleOrders",
    "OTIFPassedOrders", "OverdueUnits",
)
COLUMNS = (
    ("Month", "Month", 1.15, "MMM yyyy", "Left"),
    ("RevenueLKR", "Revenue (LKR)", 1.55, "#,##0.00", "Right"),
    ("GrossProfitLKR", "Gross profit (LKR)", 1.55, "#,##0.00", "Right"),
    ("OperatingProfitLKR", "Operating profit (LKR)", 1.60, "#,##0.00", "Right"),
    ("OEE", "OEE", .85, "P2", "Right"),
    ("OTIF", "OTIF", .85, "P2", "Right"),
    ("SalesOrders", "Orders", .85, "#,##0", "Right"),
    ("OverdueUnits", "Overdue units", 1.10, "#,##0", "Right"),
)

def fetch(server, driver):
    con=connect(server,"IM_DW",driver)
    try:
        con.timeout=180
        result={}
        for k in ("Monthly","Controls"):
            cur=con.cursor()
            try:
                cur.execute(SQL[k])
                names=[d[0] for d in cur.description]
                result[k]=[dict(zip(names,r)) for r in cur.fetchall()]
            finally:
                cur.close()
        return result["Monthly"],result["Controls"]
    finally:
        con.close()

def validate(rows, controls):
    if len(controls)!=1:
        raise ValueError("Expected one executive control row")
    if [r["YearMonthKey"] for r in rows]!=MONTHS:
        raise ValueError("Expected 36 distinct ordered monthly rows")
    for row in rows:
        if not set(FIELDS)<=row.keys():
            raise ValueError("Monthly extract is missing required fields")
        key=row["YearMonthKey"]
        month=row["Month"].date() if isinstance(row["Month"],dt.datetime) else row["Month"]
        if row["Year"]!=key//100 or month!=dt.date(key//100,key%100,1):
            raise ValueError("Invalid reporting period")
        for f in FIELDS:
            if f!="Month": dec(row[f])
        if not 0<=row["ProductiveIdealMinutes"]<=row["PlannedMinutes"]:
            raise ValueError("Invalid weighted OEE numerator")
        if not 0<=row["OTIFPassedOrders"]<=row["OTIFEligibleOrders"]<=row["SalesOrders"]:
            raise ValueError("Invalid OTIF count hierarchy")
        if abs(dec(row["RevenueLKR"])-dec(row["COGSLKR"])-dec(row["GrossProfitLKR"]))>Decimal(".05"):
            raise ValueError("Gross profit mismatch for a month")
        if abs(dec(row["GrossProfitLKR"])-dec(row["FreightCostLKR"])-dec(row["OperatingExpenseLKR"])-dec(row["ProductionLossLKR"])-dec(row["OperatingProfitLKR"]))>Decimal(".05"):
            raise ValueError("Operating profit mismatch for a month")
    m=metric_totals(rows); ctrl=controls[0]
    checks=[]
    for key in ("RevenueLKR","GrossProfitLKR","OperatingProfitLKR","OEE","OTIF","SalesOrders","OverdueUnits"):
        tolerance=Decimal(".000001") if key in ("OEE","OTIF") else Decimal(".05") if key.endswith("LKR") else Decimal(0)
        actual=m[key]; expected=ctrl[key]
        if actual is None or expected is None or abs(dec(actual)-dec(expected))>tolerance:
            raise ValueError(f"Reconciliation failed: {key}, {actual}, {expected}")
        checks.append((key,actual))
    if ctrl["MonthlyRecords"]!=len(rows):
        raise ValueError("Monthly record count reconciliation failed")
    checks.append(("MonthlyRecords",len(rows)))
    return checks

def csv_text(rows):
    output=io.StringIO(newline="")
    w=csv.DictWriter(output,fieldnames=FIELDS,extrasaction="ignore",lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k:r[k].isoformat() if isinstance(r[k],dt.date) else r[k] for k in FIELDS})
    return output.getvalue()

def e(parent, tag, text=None, **attrs):
    elem=ET.SubElement(parent,f"{{{NS}}}{tag}",attrs)
    if text is not None:elem.text=str(text)
    return elem

def rd(parent,tag,text):
    ET.SubElement(parent,f"{{{RD}}}{tag}").text=str(text)

def inches(x):
    return f"{x:.3f}in"

def textbox(parent,name,text,*,width=None,height=None,top=None,left=None,
            size=9,bold=False,color="#20354B",bg=None,align="Left",fmt=None,
            border=False):
    tb=e(parent,"Textbox",Name=name)
    e(tb,"CanGrow","true");e(tb,"KeepTogether","true")
    para=e(e(tb,"Paragraphs"),"Paragraph")
    run=e(e(para,"TextRuns"),"TextRun");e(run,"Value",text)
    rs=e(run,"Style")
    e(rs,"FontFamily","Calibri");e(rs,"FontSize",f"{size}pt");e(rs,"Color",color)
    if bold:e(rs,"FontWeight","Bold")
    if fmt:e(rs,"Format",fmt)
    e(e(para,"Style"),"TextAlign",align)
    for tag,val in (("Top",top),("Left",left),("Height",height),("Width",width)):
        if val is not None:e(tb,tag,inches(val))
    st=e(tb,"Style")
    if border:
        b=e(st,"Border");e(b,"Color","#DCE3EB");e(b,"Style","Solid")
    if bg:e(st,"BackgroundColor",bg)
    for tag,val in (("PaddingLeft","4pt"),("PaddingRight","4pt"),("PaddingTop","3pt"),("PaddingBottom","3pt")):e(st,tag,val)
    e(st,"VerticalAlign","Middle")
    return tb

def ratio_expr(kind,total=False):
    n,d=("ProductiveIdealMinutes","PlannedMinutes") if kind=="OEE" else ("OTIFPassedOrders","OTIFEligibleOrders")
    def f(x):
        base=f"Fields!{x}.Value"
        return f'Sum({base}, "MonthlyPerformance")' if total else base
    # VB If is short circuit; use a null result for an undefined rate.
    return f"=If({f(d)} = 0, Nothing, {f(n)} / {f(d)})"

def format_detail(key,total=False):
    if key=="Month":return "TOTAL" if total else "=Fields!Month.Value"
    if key in ("OEE","OTIF"):return ratio_expr(key,total)
    return f'=Sum(Fields!{key}.Value, "MonthlyPerformance")' if total else f"=Fields!{key}.Value"

def rdl_bytes(server="localhost"):
    if server.lower() not in ("localhost",".","(local)","127.0.0.1"):
        raise ValueError("Local SQL Server only")
    root=ET.Element(f"{{{NS}}}Report")
    e(root,"AutoRefresh","0")
    ds=e(e(root,"DataSources"),"DataSource",Name="IM_DW")
    cp=e(ds,"ConnectionProperties");e(cp,"DataProvider","SQL")
    e(cp,"ConnectString",f"Data Source={server};Initial Catalog=IM_DW;Encrypt=True;TrustServerCertificate=True")
    e(cp,"IntegratedSecurity","true")
    data=e(e(root,"DataSets"),"DataSet",Name="MonthlyPerformance")
    query=e(data,"Query");e(query,"DataSourceName","IM_DW")
    qp=e(e(query,"QueryParameters"),"QueryParameter",Name="@ReportingYear")
    e(qp,"Value","=Parameters!ReportingYear.Value")
    src=SQL["Monthly"].strip()
    end="ORDER BY f.YearMonthKey"
    if not src.endswith(end):raise ValueError("Monthly SQL contract changed")
    command=src[:-len(end)]+"WHERE (@ReportingYear = 0 OR f.YearMonthKey / 100 = @ReportingYear)\n"+end
    e(query,"CommandText",command);e(query,"Timeout","180")
    fields=e(data,"Fields")
    for key in FIELDS:
        field=e(fields,"Field",Name=key);e(field,"DataField",key)
        typename=("System.DateTime" if key=="Month" else "System.Int32" if key in ("Year","YearMonthKey") else "System.Int64" if key in ("SalesOrders","OTIFEligibleOrders","OTIFPassedOrders","OverdueUnits") else "System.Decimal")
        rd(field,"TypeName",typename)
    param=e(e(root,"ReportParameters"),"ReportParameter",Name="ReportingYear")
    e(param,"DataType","Integer")
    e(e(e(param,"DefaultValue"),"Values"),"Value","0")
    e(param,"Prompt","Reporting year")
    pv=e(e(param,"ValidValues"),"ParameterValues")
    for year,label in [(0,"All years"),(2023,"2023"),(2024,"2024"),(2025,"2025")]:
        v=e(pv,"ParameterValue");e(v,"Value",year);e(v,"Label",label)

    # Define the report parameter panel layout.
    layout = e(root, "ReportParametersLayout")
    grid = e(layout, "GridLayoutDefinition")

    e(grid, "NumberOfColumns", "1")
    e(grid, "NumberOfRows", "1")

    cells = e(grid, "CellDefinitions")
    cell = e(cells, "CellDefinition")

    e(cell, "ColumnIndex", "0")
    e(cell, "RowIndex", "0")
    e(cell, "ParameterName", "ReportingYear")

    section=e(e(root,"ReportSections"),"ReportSection")
    body=e(section,"Body"); items=e(body,"ReportItems")
    textbox(items,"ReportTitle","IM APPAREL MANUFACTURING | Monthly supply chain performance",
            width=9.5,height=.42,top=0,left=0,size=17,bold=True,color="White",bg="#20354B")
    textbox(items,"ReportScope",'="Period: " & If(Parameters!ReportingYear.Value = 0, "2023–2025", CStr(Parameters!ReportingYear.Value)) & " | Synthetic ERP | IM_DW warehouse"',
            width=9.5,height=.32,top=.44,left=0,size=10)
    textbox(items,"SummaryNote","Weighted OEE and OTIF are ratios of additive totals. Financial amounts are LKR.",
            width=9.5,height=.30,top=.77,left=0,size=9,color="#64748B")

    tab=e(items,"Tablix",Name="MonthlyPerformanceTable")
    tbody=e(tab,"TablixBody");cols=e(tbody,"TablixColumns")
    for key,label,width,fmt,align in COLUMNS:e(e(cols,"TablixColumn"),"Width",inches(width))
    rows=e(tbody,"TablixRows")
    for rowtype,h in (("Header",.46),("Detail",.28),("Total",.32)):
        row=e(rows,"TablixRow");e(row,"Height",inches(h));cells=e(row,"TablixCells")
        for key,label,width,fmt,align in COLUMNS:
            contents=e(e(cells,"TablixCell"),"CellContents")
            head=rowtype=="Header";total=rowtype=="Total"
            textbox(contents,rowtype+key,label if head else format_detail(key,total),
                    bold=head or total,color="White" if head or total else "#20354B",
                    bg="#0D9488" if head else "#20354B" if total else '=If(RowNumber(Nothing) Mod 2 = 0, "#F1F5F9", "White")',
                    align=align,fmt=None if head or (total and key=="Month") else fmt,border=True)
    cm=e(e(tab,"TablixColumnHierarchy"),"TablixMembers")
    for _ in COLUMNS:e(cm,"TablixMember")
    rm=e(e(tab,"TablixRowHierarchy"),"TablixMembers")
    h=e(rm,"TablixMember");e(h,"KeepWithGroup","After");e(h,"RepeatOnNewPage","true")
    detail=e(rm,"TablixMember");e(detail,"Group",Name="Details")
    t=e(rm,"TablixMember");e(t,"KeepWithGroup","Before")
    e(tab,"DataSetName","MonthlyPerformance")
    e(tab,"Top","1.120in");e(tab,"Left","0in")
    e(tab,"Height",inches(.46+.28+.32))
    e(tab,"Width",inches(sum(x[2] for x in COLUMNS)))
    e(body,"Height","2.200in")
    e(section,"Width","9.500in")
    page=e(section,"Page")
    foot=e(page,"PageFooter");e(foot,"Height","0.320in")
    e(foot,"PrintOnFirstPage","true");e(foot,"PrintOnLastPage","true")
    fi=e(foot,"ReportItems")
    textbox(fi,"FooterText",'="IM Apparel Manufacturing | " & Globals!PageNumber & " / " & Globals!TotalPages',
            width=9.5,height=.29,top=0,left=0,size=8,align="Right",color="#64748B")
    e(page,"PageHeight","8.270in");e(page,"PageWidth","11.690in")
    for edge in ("LeftMargin","RightMargin","TopMargin","BottomMargin"):e(page,edge,"0.600in")
    rd(root,"ReportUnitType","Inch")
    ET.indent(root,space="  ")
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)

def generate(root,rows,controls,server="localhost"):
    checks=validate(rows,controls)
    root=Path(root)
    targets={
        root/"tableau"/"IM_Monthly_Performance.csv":csv_text(rows).encode("utf-8-sig"),
        root/"paginated"/"IM_Monthly_Performance.rdl":rdl_bytes(server),
    }
    for path in targets:
        if path.exists():raise FileExistsError(f"Output exists: {path}; choose a new --output-root.")
    for path,content in targets.items():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:f.write(content)
    for name,v in checks:print(f"{name:<25} {str(v):>20} PASS")
    return tuple(targets)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--server",default="localhost")
    p.add_argument("--driver",default="ODBC Driver 17 for SQL Server")
    p.add_argument("--output-root",default="reports")
    args=p.parse_args()
    rows,controls=fetch(args.server,args.driver)
    for path in generate(args.output_root,rows,controls,args.server):print(f"Saved: {path}")
    print("PHASE 12 DATA RECONCILIATION: PASS (8 checks)")
    print("Open the RDL in Report Builder and upload only the aggregate CSV to Tableau Public if you accept public sharing.")

if __name__=="__main__":
    main()
