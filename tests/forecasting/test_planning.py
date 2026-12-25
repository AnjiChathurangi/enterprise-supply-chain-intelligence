import unittest
import numpy as np
import pandas as pd

from src.forecasting.planning import (
    MONTHS, MODELS, predict, choose_model, rolling_predictions, metrics,
    forecast_products, policy_recommendation, plan_inventory,
)


def policy(**kw):
    return {"ReplenishmentStatus":"Reorder","InventoryPositionQuantity":0,
            "StandardLeadTimeDays":10,"MinimumOrderQuantity":50,**kw}


class PlanningTests(unittest.TestCase):
    def test_constant(self):
        for model in MODELS:
            with self.subTest(model=model):
                np.testing.assert_allclose(predict(np.full(24, 10), model), [10, 10, 10])

    def test_seasonal(self):
        self.assertEqual(list(predict(np.tile(np.arange(1,13),2),"SeasonalNaive")), [1,2,3])

    def test_selection_ignores_test_year(self):
        y=np.tile(np.arange(1,13),3).astype(float)
        a=choose_model(y)
        y[24:]=10000
        self.assertEqual(choose_model(y),a)
        self.assertEqual(a[0],"SeasonalNaive")

    def test_rolling_no_lookahead(self):
        y=np.arange(36)+1
        self.assertEqual(rolling_predictions(y,"Naive",(24,))[0],(24,25,24))

    def test_zero_metric(self):
        self.assertTrue(np.isnan(metrics([0],[1])["WAPE_pct"]))

    def test_forecast_reconcile(self):
        d=pd.DataFrame({"ProductID":"P","YearMonthKey":[int(str(m).replace("-","")) for m in MONTHS],
                        "Quantity":10})
        hist,s,b,f,m=forecast_products(d,{"ProductCount":1,"OrderedQuantity":360})
        self.assertEqual((len(hist),len(s),len(b),len(f),len(m)),(36,4,24,3,4))
        self.assertAlmostEqual(f.ForecastQuantity.sum(),30)
        with self.assertRaises(ValueError):
            forecast_products(d,{"ProductCount":1,"OrderedQuantity":361})

    def test_reorder(self):
        r=policy_recommendation(policy(),np.full(90,10))
        self.assertEqual(r["ProposedSafetyStock"],0)
        self.assertEqual(r["ProposedReorderPoint"],100)
        self.assertEqual(r["ProposedOrderQuantity"],400)

    def test_moq(self):
        self.assertEqual(policy_recommendation(policy(MinimumOrderQuantity=1000),np.full(90,10))["ProposedOrderQuantity"],1000)

    def test_no_reorder(self):
        self.assertEqual(policy_recommendation(policy(InventoryPositionQuantity=500),np.full(90,10))["ProposedOrderQuantity"],0)

    def test_review(self):
        for row,daily,status in [
            (policy(ReplenishmentStatus="Missing Snapshot"),np.full(90,10),"Review snapshot"),
            (policy(StandardLeadTimeDays=None),np.full(90,10),"Review policy"),
            (policy(StandardLeadTimeDays=0),np.full(90,10),"Review lead time"),
            (policy(),np.zeros(90),"Review no observed consumption"),
        ]:
            with self.subTest(status=status):
                r=policy_recommendation(row,daily)
                self.assertEqual(r["PlanningStatus"],status)
                self.assertIsNone(r["ProposedOrderQuantity"])

    def test_daily_zero_fill_separate_units(self):
        p=pd.DataFrame([{"PolicyID":"1","WarehouseID":"W","MaterialID":"M","UnitOfMeasure":"KG",**policy()}])
        c=pd.DataFrame([{"WarehouseID":"W","MaterialID":"M","UnitOfMeasure":"M",
                         "ConsumptionDate":"2025-12-31","Quantity":900}])
        self.assertEqual(plan_inventory(c,p).iloc[0].PlanningStatus,"Review no observed consumption")
