"""Historical demand forecasting and inventory policy recommendations, read-only."""
from __future__ import annotations

import argparse
import math
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

MONTHS = pd.period_range("2023-01", "2025-12", freq="M")
FUTURE = pd.period_range("2026-01", "2026-03", freq="M")
CUTOFF = pd.Timestamp("2025-12-31")
DAYS = pd.date_range(end=CUTOFF, periods=90)
MODELS = ("Naive", "SeasonalNaive", "MovingAverage3", "LinearTrend")
KEYS = ["WarehouseID", "MaterialID", "UnitOfMeasure"]
SQL = {
    "context": "SELECT AsOfDateKey FROM reporting.vw_ReportingContext",
    "demand": """
        SELECT ProductID, YearMonthKey, SUM(OrderedQuantity) AS Quantity
        FROM reporting.vw_ProductDemandMonthly
        GROUP BY ProductID, YearMonthKey
    """,
    "control": """
        SELECT COUNT(DISTINCT p.ProductID) AS ProductCount,
               SUM(CONVERT(BIGINT,f.OrderedQuantity)) AS OrderedQuantity
        FROM fact.SalesOrder f JOIN dim.Product p ON p.ProductKey=f.ProductKey
        WHERE f.OrderDateKey BETWEEN 20230101 AND 20251231
    """,
    "consumption": """
        SELECT w.WarehouseID, m.MaterialID, f.UnitOfMeasure,
               d.FullDate AS ConsumptionDate, SUM(f.ConsumedQuantity) AS Quantity
        FROM fact.MaterialConsumption f
        JOIN dim.Warehouse w ON w.WarehouseKey=f.WarehouseKey
        JOIN dim.Material m ON m.MaterialKey=f.MaterialKey
        JOIN dim.[Date] d ON d.DateKey=f.ConsumptionDateKey
        WHERE f.ConsumptionDateKey BETWEEN 20251003 AND 20251231
        GROUP BY w.WarehouseID,m.MaterialID,f.UnitOfMeasure,d.FullDate
    """,
    "policy": """
        SELECT v.PolicyID,v.WarehouseID,v.MaterialID,v.UnitOfMeasure,
               v.MaterialName,v.WarehouseName,v.PreferredSupplierName,
               v.ReplenishmentStatus,v.StockQuantity,v.OpenPurchaseQuantity,
               v.InventoryPositionQuantity,v.ReorderPoint,v.TargetStock,
               v.MinimumOrderQuantity,v.RecommendedOrderQuantity,
               m.StandardLeadTimeDays
        FROM reporting.vw_InventoryReplenishment v
        JOIN dim.Material m ON m.MaterialKey=v.MaterialKey
    """,
}


def predict(history, model, horizon=3):
    y = np.asarray(history, dtype=float)
    if len(y) < 12 or horizon < 1 or horizon > 12 or not np.isfinite(y).all() or (y < 0).any():
        raise ValueError("Invalid forecast history or horizon")
    if model == "Naive":
        p = np.repeat(y[-1], horizon)
    elif model == "SeasonalNaive":
        p = y[-12:][:horizon]
    elif model == "MovingAverage3":
        p = np.repeat(y[-3:].mean(), horizon)
    elif model == "LinearTrend":
        slope, intercept = np.polyfit(np.arange(len(y)), y, 1)
        p = intercept + slope * np.arange(len(y), len(y) + horizon)
    else:
        raise ValueError(f"Unknown model: {model}")
    return np.maximum(p, 0)


def rolling_predictions(y, model, origins):
    records = []
    for origin in origins:
        for h, value in enumerate(predict(y[:origin], model)):
            records.append((origin + h, y[origin + h], value))
    return records


def metrics(actual, predicted):
    a, p = np.asarray(actual), np.asarray(predicted)
    error = p - a
    return {"MAE": float(np.abs(error).mean()),
            "RMSE": float(np.sqrt(np.mean(error ** 2))),
            "WAPE_pct": float(np.abs(error).sum() * 100 / a.sum()) if a.sum() else np.nan,
            "Bias_pct": float(error.sum() * 100 / a.sum()) if a.sum() else np.nan}


def choose_model(y):
    scores = {}
    for model in MODELS:
        rows = rolling_predictions(y, model, (12, 15, 18, 21))
        scores[model] = metrics([r[1] for r in rows], [r[2] for r in rows])["MAE"]
    return min(MODELS, key=scores.get), scores


def forecast_products(raw, control):
    d = raw.copy()
    if d["ProductID"].isna().any() or d.duplicated(["ProductID","YearMonthKey"]).any():
        raise ValueError("Invalid demand grain")
    d["Month"] = pd.to_datetime(d["YearMonthKey"].astype(str), format="%Y%m").dt.to_period("M")
    d["Quantity"] = pd.to_numeric(d["Quantity"])
    if not d["Month"].isin(MONTHS).all() or not np.isfinite(d["Quantity"]).all() or (d["Quantity"] < 0).any():
        raise ValueError("Invalid demand observations")
    if d["ProductID"].nunique() != int(control["ProductCount"]) or d["Quantity"].sum() != int(control["OrderedQuantity"]):
        raise ValueError("Demand does not reconcile to fact.SalesOrder")
    history, selection, backtest, future = [], [], [], []
    for product, group in d.groupby("ProductID"):
        y = group.set_index("Month")["Quantity"].reindex(MONTHS, fill_value=0).to_numpy(float)
        history.extend({"ProductID": product, "Month": str(m), "Quantity": a} for m,a in zip(MONTHS,y))
        model, scores = choose_model(y)
        selection.extend({"ProductID":product,"Model":k,"ValidationMAE":v,"Selected":k==model} for k,v in scores.items())
        for name, candidate in [("Selected",model),("SeasonalBaseline","SeasonalNaive")]:
            for i,a,p in rolling_predictions(y,candidate,(24,27,30,33)):
                backtest.append({"ProductID":product,"Month":str(MONTHS[i]),"Approach":name,
                                 "Model":candidate,"Actual":a,"Forecast":p})
        for m,p in zip(FUTURE,predict(y,model)):
            future.append({"ProductID":product,"Month":str(m),"Model":model,"ForecastQuantity":p})
    history, selection, backtest, future = map(pd.DataFrame,(history,selection,backtest,future))
    report=[]
    for approach,g in backtest.groupby("Approach"):
        report.append({"Approach":approach,"Level":"Product-month",**metrics(g.Actual,g.Forecast)})
        enterprise=g.groupby("Month")[["Actual","Forecast"]].sum()
        report.append({"Approach":approach,"Level":"Enterprise-month",**metrics(enterprise.Actual,enterprise.Forecast)})
    return history,selection,backtest,future,pd.DataFrame(report)


def policy_recommendation(row, daily):
    """95% normal-demand planning approximation using standard material lead time."""
    empty = {k: None for k in ("DailyMean","DailyStd","ProposedSafetyStock","ProposedReorderPoint",
                              "ProposedTargetStock","ProposedOrderQuantity")}
    if row["ReplenishmentStatus"] not in ("Reorder","Sufficient"):
        return {**empty,"PlanningStatus":"Review snapshot"}
    fields = ("InventoryPositionQuantity","StandardLeadTimeDays","MinimumOrderQuantity")
    if any(pd.isna(row[k]) or not math.isfinite(float(row[k])) or float(row[k]) < 0 for k in fields):
        return {**empty,"PlanningStatus":"Review policy"}
    lead = float(row["StandardLeadTimeDays"])
    if lead <= 0:
        return {**empty,"PlanningStatus":"Review lead time"}
    y = np.asarray(daily,dtype=float)
    if len(y)!=90 or not np.isfinite(y).all() or (y<0).any():
        raise ValueError("Invalid daily consumption history")
    if y.sum()==0:
        return {**empty,"PlanningStatus":"Review no observed consumption"}
    mean,std = float(y.mean()),float(y.std(ddof=1))
    ss = 1.644853626951 * std * math.sqrt(lead)
    rop = mean * lead + ss
    target = mean * (lead+30) + 1.644853626951 * std * math.sqrt(lead+30)
    position = float(row["InventoryPositionQuantity"])
    # Round up to 0.001 unit; retain original units and minimum order quantity.
    up = lambda x: math.ceil(x*1000)/1000
    reorder = up(rop)
    target = up(target)
    quantity = up(max(target-position,float(row["MinimumOrderQuantity"]))) if position<=reorder else 0.0
    return {"DailyMean":mean,"DailyStd":std,"ProposedSafetyStock":up(ss),
            "ProposedReorderPoint":reorder,"ProposedTargetStock":target,
            "ProposedOrderQuantity":quantity,"PlanningStatus":"Review reorder" if quantity>0 else "No reorder"}


def plan_inventory(consumption, policies):
    if policies["PolicyID"].isna().any() or policies["PolicyID"].duplicated().any() or policies.duplicated(KEYS).any():
        raise ValueError("Duplicate or missing inventory policy")
    c=consumption.copy()
    c["ConsumptionDate"]=pd.to_datetime(c["ConsumptionDate"])
    c["Quantity"]=pd.to_numeric(c["Quantity"])
    if c.duplicated(KEYS+["ConsumptionDate"]).any() or not c["ConsumptionDate"].isin(DAYS).all():
        raise ValueError("Invalid consumption grain or period")
    if not np.isfinite(c["Quantity"]).all() or (c["Quantity"]<0).any():
        raise ValueError("Invalid consumption values")
    groups={k:g.set_index("ConsumptionDate")["Quantity"].reindex(DAYS,fill_value=0).to_numpy(float)
            for k,g in c.groupby(KEYS)}
    results=[]
    for row in policies.to_dict("records"):
        y=groups.get(tuple(row[k] for k in KEYS),np.zeros(90))
        results.append({**row,**policy_recommendation(row,y)})
    return pd.DataFrame(results)


def fetch():
    from src.reporting.excel_report import connect
    con=connect("localhost","IM_DW","ODBC Driver 17 for SQL Server")
    try:
        con.timeout=600
        data={}
        for name,sql in SQL.items():
            print(f"Loading {name}...",flush=True)
            cursor=con.cursor()
            try:
                cursor.execute(sql)
                data[name]=pd.DataFrame.from_records([tuple(r) for r in cursor.fetchall()],
                                                        columns=[d[0] for d in cursor.description])
            finally:
                cursor.close()
        return data
    finally:
        con.close()


def run(output):
    data=fetch()
    if list(data["context"].AsOfDateKey)!=[20251231]:
        raise ValueError("This experiment requires the 2025-12-31 warehouse cutoff")
    hist,sel,back,future,score=forecast_products(data["demand"],data["control"].iloc[0])
    inventory=plan_inventory(data["consumption"],data["policy"])
    output=Path(output)
    output.mkdir(parents=True,exist_ok=False)
    enterprise=future.groupby("Month",as_index=False)["ForecastQuantity"].sum()
    reports={"demand_history":hist,"model_selection":sel,"backtest_2025":back,
             "forecast_2026_q1":future,"forecast_accuracy":score,
             "enterprise_forecast_2026_q1":enterprise,"inventory_recommendations":inventory}
    for name,table in reports.items():
        table.to_csv(output/f"{name}.csv",index=False)
    print(f"Products: {hist.ProductID.nunique()} | Historical demand: {hist.Quantity.sum():,.0f}")
    print(score.to_string(index=False))
    print(enterprise.to_string(index=False))
    print(inventory.PlanningStatus.value_counts().to_string())
    print(f"Inventory policies: {len(inventory)}")
    print(f"PHASE 14 REPORT GENERATION: PASS\nOutput: {output}")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",default="reports/forecasting/"+datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    run(parser.parse_args().output)


if __name__=="__main__":
    main()
