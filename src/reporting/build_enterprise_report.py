"""Build a separate Power BI legacy-report candidate from the supplied template.

Usage: python build_enterprise_report.py template.zip semantic_model.json output.zip
No external dependencies or connection changes; original files are read-only.
Power BI Desktop must still open and render the candidate for final acceptance.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

D = copy.deepcopy

def js(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

def lit(value):
    return {"expr": {"Literal": {"Value": value}}}

def quoted(value):
    return lit("'" + value.replace("'", "''") + "'")

def ref(table, name):
    return (table, name)

C = lambda name: ref("Calendar", name)
F = lambda name: ref("Factory", name)
M = ref

# A field is (table, column_or_measure). All fields resolve against TMSL.
class Builder:
    def __init__(self, report, model):
        self.report = report
        self.tables = {t["name"]: t for t in model["tables"]}
        self.measures = {(t["name"], m["name"]): m for t in model["tables"] for m in t.get("measures", [])}
        self.columns = {(t["name"], c["name"]): c for t in model["tables"] for c in t.get("columns", [])}
        self.relations = {(r["fromTable"], r["toTable"]) for r in model["relationships"] if r.get("isActive", True)}
        self.sections = {int(p["displayName"][:2]): p for p in report["sections"]}
        assert set(self.sections) == set(range(1, 11)), "Unexpected page registry"
        self.template = {json.loads(v["config"])["name"]: v for v in self.sections[2]["visualContainers"]}
        self.generated = []
        self.ids = {json.loads(v["config"])["name"] for p in report["sections"] for v in p["visualContainers"]}

    def clone(self, template_id, box, label):
        v = D(self.template[template_id])
        c = json.loads(v["config"])
        ident = hashlib.sha256(f"IM_REPORT/{self.page_number}/{label}/{len(self.visuals)}".encode()).hexdigest()[:20]
        assert ident not in self.ids
        self.ids.add(ident)
        c["name"] = ident
        x, y, w, h = box
        z = len(self.visuals)
        p = dict(x=x, y=y, width=w, height=h, z=z, tabOrder=z)
        c["layouts"] = [{"id": 0, "position": p}]
        v.update(x=float(x), y=float(y), width=float(w), height=float(h), z=float(z))
        # The input template has prototypeQuery only; never retain cached query or transforms.
        for key in ("query", "dataTransforms"):
            v.pop(key, None)
        v["filters"] = "[]"
        v["config"] = js(c)
        self.visuals.append(v)
        return v, c

    def finish(self, v, c):
        v["config"] = js(c)

    def fields(self, roles, sort=None, ascending=True):
        aliases = {}
        selects = []
        expressions = {}
        projections = {}
        for role, fields in roles.items():
            projections[role] = []
            for field in fields:
                table, prop = field
                assert field in self.columns or field in self.measures, f"Missing model field: {field}"
                if field not in expressions:
                    if table not in aliases:
                        aliases[table] = f"t{len(aliases)}"
                    kind = "Measure" if field in self.measures else "Column"
                    expr = {kind: {"Expression": {"SourceRef": {"Source": aliases[table]}}, "Property": prop}}
                    expressions[field] = expr
                    selects.append({**D(expr), "Name": f"{table}.{prop}", "NativeReferenceName": prop})
                item = {"queryRef": f"{table}.{prop}"}
                if role in ("Category", "Rows") and not projections[role]:
                    item["active"] = True
                if role == "Values" and len(roles) == 1 and field in self.columns:
                    item["active"] = True
                projections[role].append(item)
        query = {"Version": 2, "From": [{"Name": a, "Entity": t, "Type": 0} for t, a in aliases.items()], "Select": selects}
        if sort is not None:
            query["OrderBy"] = [{"Direction": 1 if ascending else 2, "Expression": D(expressions[sort])}]
        return projections, query

    def bind(self, c, roles, sort=None, ascending=True):
        sv = c["singleVisual"]
        sv["projections"], sv["prototypeQuery"] = self.fields(roles, sort, ascending)
        sv.pop("cachedFilterDisplayItems", None)

    def title(self, sv, title):
        sv["vcObjects"] = {"title": [{"properties": {"show": lit("true"), "text": quoted(title)}}]}

    def check_grain(self, dimensions, measures):
        for t, n in dimensions:
            for mt, mn in measures:
                if t != mt and (mt, t) not in self.relations:
                    raise ValueError(f"Unrelated field {t}.{n} vs {mt}.{mn}")

    def start(self, number, subtitle, slicer=None, years=True):
        self.page_number = number
        self.visuals = []
        self.slicers = []
        self.exclude_year = []
        self.data_visuals = []
        self.page = self.sections[number]
        self.page["visualContainers"] = self.visuals
        pc = json.loads(self.page["config"])
        pc.pop("relationships", None)
        self.page["config"] = js(pc)
        for template, box, label in [
            ("85f8c57d85705e93ec6e", (0,0,1440,70), "header background"),
            ("16d00c6ca77ab56b5274", (10,0,1420,70), "header"),
            ("8276c7f8b1e624607802", (0,70,200,830), "sidebar"),
            ("92b610ae2766a700e821", (10,90,180,650), "navigation"),
        ]:
            self.clone(template, box, label)
        v,c = self.clone("f1a39ec4820b18310936", (220,82,690 if years and slicer else 900,80), "title")
        sv = c["singleVisual"]
        sv["vcObjects"]["title"][0]["properties"]["text"] = quoted(self.page["displayName"][3:])
        sv["vcObjects"]["title"][0]["properties"]["fontSize"] = lit("24D")
        sv["vcObjects"]["subTitle"][0]["properties"]["text"] = quoted(subtitle)
        sv["vcObjects"]["subTitle"][0]["properties"]["fontSize"] = lit("12D")
        self.finish(v,c)
        if years:
            v,c = self.clone("1bfbcd2bba0d04d2b5a1",(1170,84,250,76),"year slicer")
            self.slicers.append((c["name"], "Calendar"))
        if slicer:
            v,c = self.clone("659ff7e96ee932e06490",(920,84,240,76),"dimension slicer")
            self.bind(c, {"Values": [slicer]})
            sv = c["singleVisual"]
            sv["objects"]["general"] = [{"properties": {}}]
            sv["objects"]["header"][0]["properties"]["text"] = quoted("")
            self.title(sv, slicer[0])
            if slicer == F("FactoryName"):
                # Native basic filter from the completed procurement page.
                native_filter = json.loads(self.template["17adb1660e56987a295c"]["filters"])
                for item in native_filter:
                    item["name"] = hashlib.sha256((c["name"] + "/factory_filter").encode()).hexdigest()[:20]
                v["filters"] = js(native_filter)
            self.finish(v,c)
            self.slicers.append((c["name"], slicer[0]))

    def card(self, field, title, i, n=5, fixed=False):
        width = (1200 - (n-1)*12) // n
        v,c = self.clone("1f80fee273b2a9081744", (220+i*(width+12),169,width,105), title)
        self.bind(c, {"Values":[field]}, field, False)
        sv = c["singleVisual"]
        fmt = self.measures[field].get("formatString", "")
        sv["objects"]["labels"][0]["properties"] = {
            "fontSize": lit("24D"), "labelDisplayUnits": lit("1D" if "%" in fmt or "%" in field[1] else "0D"),
            "labelPrecision": lit("2L" if "%" in field[1] or " LKR" in field[1] or "Average" in field[1] else "0L")
        }
        sv["objects"]["categoryLabels"][0]["properties"] = {"show":lit("false")}
        self.title(sv,title)
        self.finish(v,c)
        self.data_visuals.append((c["name"],[field]))
        if fixed: self.exclude_year.append(c["name"])

    def cards(self, values):
        for i, item in enumerate(values):
            self.card(item[0], item[1], i, len(values), len(item)>2 and item[2])

    def chart(self, slot, title, category, measures, *, kind="bar", tips=(), top=None, fixed=False):
        self.check_grain([category],list(measures)+list(tips))
        template = {"bar":"93cd32f8d4413bb4cb90", "column":"17adb1660e56987a295c", "line":"31d64c8ba295b1ade7d0"}[kind]
        x = 220 if slot%2==0 else 826
        y = 286 if slot<2 else 492
        v,c = self.clone(template,(x,y,594,194),title)
        roles = {"Category":[category], "Y":list(measures)}
        if tips: roles["Tooltips"] = list(tips)
        chronological = kind=="line" or category[0]=="Calendar"
        self.bind(c, roles, category if chronological else measures[0], chronological)
        sv = c["singleVisual"]
        # Remove hard-coded axis ranges/units and references to old measures.
        sv["objects"] = {"labels":[{"properties":{"show":lit("false")}}]}
        self.title(sv,title)
        if top:
            assert category in self.columns
            ct,cn=category; mt,mn=measures[0]
            aliases={ct:"c"}
            if mt != ct: aliases[mt]="m"
            col=lambda source: {"Column":{"Expression":{"SourceRef":source},"Property":cn}}
            measure={"Measure":{"Expression":{"SourceRef":{"Source":aliases[mt]}},"Property":mn}}
            sub={"Version":2,"From":[{"Name":a,"Entity":t,"Type":0} for t,a in aliases.items()],
                 "Select":[{**col({"Source":"c"}),"Name":"field"}],
                 "OrderBy":[{"Direction":2,"Expression":measure}],"Top":top}
            v["filters"]=js([{"expression":col({"Entity":ct}),"filter":{"Version":2,
                "From":[{"Name":"subquery","Expression":{"Subquery":{"Query":sub}},"Type":2},{"Name":"c","Entity":ct,"Type":0}],
                "Where":[{"Condition":{"In":{"Expressions":[col({"Source":"c"})],"Table":{"SourceRef":{"Source":"subquery"}}}}}]},
                "type":"TopN","howCreated":0,"isHiddenInViewMode":False}])
        self.finish(v,c)
        self.data_visuals.append((c["name"],list(measures)+list(tips)))
        if fixed: self.exclude_year.append(c["name"])

    def matrix(self,title,rows,measures,*,fixed=False):
        self.check_grain(rows,measures)
        v,c = self.clone("5d08310b1b0b821b36ea",(220,698,1200,143),title)
        self.bind(c,{"Rows":rows,"Values":measures},rows[0],True)
        sv=c["singleVisual"]
        sv.pop("objects",None) # Old supplier conditional formatting must not leak.
        self.title(sv,title)
        self.finish(v,c)
        self.data_visuals.append((c["name"],measures))
        if fixed:self.exclude_year.append(c["name"])

    def end(self, note=""):
        v,c=self.clone("fa019964979e538b9adc",(220,847,1200,43),"footer")
        para=c["singleVisual"]["objects"]["general"][0]["properties"]["paragraphs"]
        para[0]["textRuns"][0]["value"]=note or "IM Apparel Manufacturing | Synthetic ERP analytics | Reporting cutoff: 31 Dec 2025"
        self.finish(v,c)
        # In the template, interaction type 3 means None. Data visual selection
        # is deliberately local; independent fact grains never cross-filter.
        relationships=[]
        for source,_ in self.data_visuals:
            for target,_ in self.data_visuals:
                if source!=target: relationships.append({"source":source,"target":target,"type":3})
            for target,_ in self.slicers:
                relationships.append({"source":source,"target":target,"type":3})
        for source,dim in self.slicers:
            for target,measures in self.data_visuals:
                relevant=all((t,dim) in self.relations or t==dim for t,n in measures)
                if (dim=="Calendar" and target in self.exclude_year) or not relevant:
                    relationships.append({"source":source,"target":target,"type":3})
        config=json.loads(self.page["config"])
        if relationships:config["relationships"]=relationships
        self.page["config"]=js(config)
        self.generated.append((self.page["displayName"],len(self.visuals)))

    def build(self):
        # 03: snapshots and dated movements share Item; replenishment is a
        # fixed-cutoff fact using Material rather than Item.
        I=lambda n:M("InventorySnapshot",n)
        R=lambda n:M("Inventory Replenishment",n)
        V=lambda n:M("InventoryMovement",n)
        self.start(3,"Stock valuation, movement and fixed-cutoff replenishment",F("FactoryName"))
        self.cards([(I("Inventory Value LKR"),"Inventory value"),(I("Inventory Positions"),"Stock positions"),(I("Zero Stock Positions"),"Zero stock positions"),(R("Reorder Positions"),"Reorder at 2025 cutoff",True),(R("Inventory Policies at Cutoff"),"Policies at 2025 cutoff",True)])
        self.chart(0,"Latest snapshot value by month",C("YearMonth"),[I("Inventory Value LKR")],kind="line")
        self.chart(1,"Inventory value by warehouse",M("Warehouse","WarehouseName"),[I("Inventory Value LKR")])
        self.chart(2,"Monthly movement value (LKR)",C("YearMonth"),[V("Inventory Inflow Value LKR"),V("Inventory Outflow Value LKR")],kind="line")
        self.chart(3,"Reorder positions by material category | 31 Dec 2025",M("Material","MaterialCategory"),[R("Reorder Positions")],fixed=True)
        self.matrix("Inventory positions by item and warehouse",[M("Warehouse","WarehouseName"),M("Item","ItemType")],[I("Inventory Value LKR"),I("Inventory Positions"),I("Zero Stock Positions")])
        self.end("Inventory: last available snapshot in selected period. Replenishment: fixed 31 Dec 2025; year slicer does not change it.")

        # 04: productive ideal minutes / planned minutes (weighted OEE).
        O=lambda n:M("ProductionOperation",n)
        P=lambda n:M("ProductionOrder",n)
        self.start(4,"Weighted OEE, production attainment, costs and losses",F("FactoryName"))
        self.cards([(O("OEE %"),"Weighted OEE"),(P("Plan Attainment %"),"Plan attainment"),(P("Accepted Units"),"Accepted units"),(P("Rejection %"),"Unit rejection"),(P("Cost per Good Unit LKR"),"Cost per good unit")])
        self.chart(0,"Monthly OEE and plan attainment",C("YearMonth"),[O("OEE %"),P("Plan Attainment %")],kind="line")
        self.chart(1,"OEE by production line",M("ProductionLine","LineName"),[O("OEE %")],tips=[O("Availability %"),O("Performance %"),O("Time Weighted Quality %")])
        self.chart(2,"Planned versus produced units",C("YearMonth"),[P("Planned Production"),P("Produced Units")],kind="line")
        self.chart(3,"Production costs by factory (LKR)",F("FactoryName"),[P("Production Material Cost LKR"),P("Production Labour Cost LKR"),P("Production Overhead Cost LKR")],kind="column")
        self.matrix("Production line performance",[M("ProductionLine","FactoryName"),M("ProductionLine","LineName")],[O("Availability %"),O("Performance %"),O("Time Weighted Quality %"),O("OEE %"),P("Plan Attainment %"),P("Cost per Good Unit LKR")])
        self.end("OEE = productive ideal minutes / planned minutes; all ratios use the existing SSAS measures.")

        # 05: defect counts do not conflate unlike units of measure.
        Q=lambda n:M("QualityInspection",n)
        Df=lambda n:M("QualityDefect",n)
        self.start(5,"Inspection coverage, defect records and production rejection",F("FactoryName"))
        self.cards([(Q("Quality Inspections"),"Quality inspections"),(Df("Defect Records"),"Defect records"),(P("Rejected Units"),"Production rejected units"),(P("Rejection %"),"Production rejection")])
        self.chart(0,"Monthly inspections",C("YearMonth"),[Q("Quality Inspections")],kind="line")
        self.chart(1,"Defect records by category (not quantity)",M("DefectCategory","DefectCategoryName"),[Df("Defect Records")])
        self.chart(2,"Production rejection by factory",F("FactoryName"),[P("Rejection %")],tips=[P("Rejected Units")])
        self.chart(3,"Inspections by inspection type",M("InspectionType","InspectionTypeName"),[Q("Quality Inspections")],kind="column")
        self.matrix("Inspection quantities by unit of measure",[M("InspectionType","InspectionTypeName"),M("QualityInspection","UnitOfMeasure")],[Q("Quality Inspections"),Q("Inspected Quantity"),Q("Inspection Rejected Quantity"),Q("Inspection Rejection %")])
        self.end("Defect records are counts of records, not rejected quantity. Inspection quantities and rates are shown only within a single UOM.")

        # 06: sales order grain is not factory-assigned; use common Customer.
        S=lambda n:M("SalesInvoice",n)
        SO=lambda n:M("SalesOrder",n)
        FF=lambda n:M("Order Fulfillment",n)
        self.start(6,"Revenue, margins, customers and product demand",M("Customer","MarketType"))
        self.cards([(S("Revenue LKR"),"Revenue"),(S("Gross Profit LKR"),"Gross profit"),(S("Gross Margin %"),"Gross margin"),(SO("Sales Orders"),"Sales orders"),(SO("Outstanding Units"),"Outstanding units")])
        self.chart(0,"Monthly revenue and gross profit (LKR)",C("YearMonth"),[S("Revenue LKR"),S("Gross Profit LKR")],kind="line")
        self.chart(1,"Top 10 customers by invoice revenue",M("Customer","CustomerName"),[S("Revenue LKR")],tips=[S("Gross Margin %")],top=10)
        self.chart(2,"Revenue by product category",M("Product","ProductCategory"),[S("Revenue LKR")],tips=[S("Gross Profit LKR"),S("Gross Margin %")],kind="column")
        self.chart(3,"Order demand versus dispatch by month",C("YearMonth"),[SO("Ordered Units"),SO("Dispatched Units")],kind="line")
        self.matrix("Customer/country performance",[M("Customer","Country"),M("Customer","CustomerName")],[S("Revenue LKR"),S("Gross Profit LKR"),S("Gross Margin %"),SO("Sales Orders"),SO("Outstanding Units")])
        self.end("Sales orders use order date; revenues use invoice date. Order-based totals are enterprise/customer scope, not factory scope.")

        # 07: shipment dates vs order cohort OTIF; never apply Product/Factory to OTIF.
        H=lambda n:M("Shipment",n)
        self.start(7,"Shipment performance, freight and order-cohort OTIF",M("Customer","MarketType"))
        self.cards([(H("Shipments"),"Shipments"),(H("Shipment On Time %"),"Shipment on-time"),(H("Average Delivery Lead Time Days"),"Avg delivery days"),(H("Freight Cost LKR"),"Freight cost"),(FF("OTIF %"),"Order OTIF")])
        self.chart(0,"OTIF by order month | status at reporting cutoff",C("YearMonth"),[FF("OTIF %")],kind="line",tips=[FF("OTIF Eligible Orders"),FF("OTIF Passed Orders")])
        self.chart(1,"Freight cost by transport mode",M("TransportMode","TransportModeName"),[H("Freight Cost LKR")],tips=[H("Shipments"),H("Average Freight LKR")])
        self.chart(2,"Shipment on-time rate by transport mode",M("TransportMode","TransportModeName"),[H("Shipment On Time %")],tips=[H("Completed Shipments"),H("Average Delivery Lead Time Days")],kind="column")
        self.chart(3,"Overdue units by customer country",M("Customer","Country"),[FF("Overdue Units")])
        self.matrix("Order fulfillment by market and country",[M("Customer","MarketType"),M("Customer","Country")],[FF("OTIF Eligible Orders"),FF("OTIF Passed Orders"),FF("OTIF %"),FF("Overdue Units")])
        self.end("Shipment metrics use shipment date; OTIF uses order date and the 31 Dec 2025 cutoff. Not-yet-due orders are excluded from OTIF.")

        # 08: operating profit has a deliberately limited dimensional scope.
        E=lambda n:M("OperatingExpense",n)
        B=lambda n:M("DepartmentBudget",n)
        self.start(8,"Profitability, expenditure and budget control",F("FactoryName"))
        self.cards([(S("Revenue LKR"),"Revenue"),(S("Gross Profit LKR"),"Gross profit"),(S("Operating Profit LKR"),"Operating profit"),(S("Operating Margin %"),"Operating margin"),(E("Budget Variance LKR"),"Budget variance")])
        self.chart(0,"Monthly revenue and operating profit (LKR)",C("YearMonth"),[S("Revenue LKR"),S("Operating Profit LKR")],kind="line")
        self.chart(1,"Operating margin by factory",F("FactoryName"),[S("Operating Margin %")],tips=[S("Operating Profit LKR")])
        self.chart(2,"Budget and actual expense by department",M("Department","DepartmentName"),[B("Budget LKR"),E("Operating Expense LKR")],kind="column")
        self.chart(3,"Budget variance by expense category (LKR)",M("ExpenseCategory","ExpenseCategoryName"),[E("Budget Variance LKR")])
        self.matrix("Department budget control",[M("Department","DepartmentName")],[B("Budget LKR"),E("Operating Expense LKR"),E("Budget Variance LKR"),E("Budget Utilization %")])
        self.end("Positive expense variance means overspend. Operating profit is defined only at date/factory scope; expense charts do not cross-filter it.")

        # 09: independent risk signals shown in their valid scope.
        ID=lambda n:M("InboundDelivery",n)
        PO=lambda n:M("PurchaseOrder",n)
        self.start(9,"Supplier, stock, capacity and fulfillment risk signals")
        self.cards([(ID("Supplier On Time %"),"Supplier on-time"),(I("Zero Stock Positions"),"Zero stock positions"),(R("Reorder Positions"),"Reorder at 2025 cutoff",True),(O("OEE %"),"Weighted OEE"),(FF("Overdue Units"),"Overdue units")])
        self.chart(0,"Top 10 suppliers by procurement exposure",M("Supplier","SupplierName"),[PO("Procurement Value LKR")],tips=[ID("Supplier On Time %")],top=10)
        self.chart(1,"Zero stock positions by warehouse",M("Warehouse","WarehouseName"),[I("Zero Stock Positions")])
        self.chart(2,"Factory OEE (capacity risk indicator)",F("FactoryName"),[O("OEE %")],kind="column")
        self.chart(3,"Overdue units by customer country",M("Customer","Country"),[FF("Overdue Units")])
        self.matrix("Supplier exposure and service indicators",[M("Supplier","SupplierName")],[PO("Procurement Value LKR"),ID("Completed Inbound Deliveries"),ID("Supplier On Time %"),ID("Average Supplier Lead Time Days")])
        self.end("Risk signals are descriptive, not predictions. Replenishment uses the fixed 31 Dec 2025 cutoff; other signals follow the reporting year.")

        # 10: intentional placeholder, not a fabricated forecast.
        self.start(10,"Demand forecasting, reorder optimization and scenario analysis",years=False)
        v,c=self.clone("fa019964979e538b9adc",(220,195,1200,130),"forecast placeholder")
        c["singleVisual"]["objects"]["general"][0]["properties"]["paragraphs"]=[
            {"textRuns":[{"value":"Forecasting and optimization will be populated after Phase 14.","textStyle":{"fontWeight":"bold","fontSize":"18pt"}}]},
            {"textRuns":[{"value":"No predicted values are displayed until the models and backtests have been validated."}]}
        ]
        self.finish(v,c)
        self.end()

        # Keep user's page order and report-level settings.
        return self.report


def main():
    p=argparse.ArgumentParser()
    p.add_argument("template",type=Path)
    p.add_argument("model",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    if args.output.resolve() in [args.template.resolve(),args.model.resolve()]:
        raise SystemExit("Output must be a new file.")
    if args.output.exists():raise SystemExit("Output already exists; choose a new path.")
    with zipfile.ZipFile(args.template) as z:
        files={n.replace("\\","/"):z.read(n) for n in z.namelist() if not n.endswith(("/", "\\"))}
    report_paths=[n for n in files if n.endswith(".Report/report.json")]
    assert len(report_paths)==1, "Expected a single legacy report.json"
    path=report_paths[0]; folder=path.rsplit("/",1)[0]
    data=json.loads(files[path])
    original=D(data)
    model=json.loads(args.model.read_text(encoding="utf-8-sig"))["create"]["database"]["model"]
    b=Builder(data,model)
    b.build()
    # Verify untouched sections, report filters and connection metadata.
    for i in (0,1):
        before=next(s for s in original["sections"] if int(s["displayName"][:2])==i+1)
        after=next(s for s in data["sections"] if int(s["displayName"][:2])==i+1)
        assert before==after
    assert original["filters"]==data["filters"]
    assert len(data["sections"])==10
    assert json.loads(files[folder+"/definition.pbir"])["datasetReference"]["byConnection"]["connectionType"]=="analysisServicesDatabaseLive"
    # Validate visual name uniqueness, canvas boundaries and query refs.
    ids=set()
    for page in data["sections"]:
        for v in page["visualContainers"]:
            c=json.loads(v["config"])
            assert c["name"] not in ids
            ids.add(c["name"])
            sv=c.get("singleVisual",{})
            q=sv.get("prototypeQuery",{})
            selected={s["Name"] for s in q.get("Select",[])}
            for entries in sv.get("projections",{}).values():
                assert all(e["queryRef"] in selected for e in entries)
            if int(page["displayName"][:2])>=3:
                assert v["x"]>=0 and v["y"]>=0 and v["x"]+v["width"]<=1440.001 and v["y"]+v["height"]<=900.001
            json.loads(v["filters"])
    files[path]=json.dumps(data,ensure_ascii=False,indent=2).encode("utf-8")
    # Do not ship machine-specific local settings or Fabric item identity.
    files={n:v for n,v in files.items() if "/.pbi/" not in n and not n.endswith("/.platform")}
    project={"version":"1.0","artifacts":[{"report":{"path":folder}}],"settings":{"enableAutoRecovery":True}}
    files["IM_Enterprise_Supply_Chain.pbip"]=json.dumps(project,indent=2).encode("utf-8")
    with zipfile.ZipFile(args.output,"x",compression=zipfile.ZIP_DEFLATED) as z:
        for n,v in files.items():
            assert not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts
            z.writestr(n,v)
    with zipfile.ZipFile(args.output) as z:
        assert z.testzip() is None
        assert z.read(folder+"/definition.pbir")==files[folder+"/definition.pbir"]
    for page,count in b.generated:print(f"{page}: {count} visual containers")
    print(f"Total report visual containers: {len(ids)}")
    print("PASS: model references, projection consistency, generated canvas bounds, existing pages, connection, ZIP integrity")
    print("Power BI render and live SSAS queries still require desktop verification.")
if __name__=="__main__":
    main()
