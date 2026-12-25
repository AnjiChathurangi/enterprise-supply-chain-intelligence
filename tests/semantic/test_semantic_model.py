"""Offline tests for the Phase 09 semantic metadata; no server connection needed."""
import json

import pytest

from src.semantic.build_semantic_model import (
    CONTRACT, DATABASE, PRIMARY_DATE, build, dtype, validate,
)


@pytest.fixture(scope="module")
def contract():
    return json.loads(CONTRACT.read_text(encoding="utf-8-sig"))


@pytest.fixture(scope="module")
def script(contract):
    return build(contract)


@pytest.fixture(scope="module")
def model(script):
    return script["create"]["database"]["model"]


@pytest.fixture(scope="module")
def tables(model):
    return {t["name"]: t for t in model["tables"]}


def test_model_contract(script):
    db = script["create"]["database"]
    assert db["name"] == db["id"] == DATABASE
    assert db["compatibilityLevel"] == 1600
    assert db["readWriteMode"] == "readWrite"


def test_all_metadata_bindings(script):
    assert validate(script) == {
        "tables": 41, "relationships": 112, "active_relationships": 101,
        "measures": 119, "hierarchies": 9,
    }


def test_safe_initial_deployment(contract):
    assert "create" in build(contract)
    assert "createOrReplace" in build(contract, replace=True)


def test_only_business_tables(contract,tables):
    for q in contract["warehouse_tables"]:
        schema,name = q.split(".")
        if schema in {"dim","fact","ref"}:
            assert ("Calendar" if q=="dim.Date" else name) in tables
        else:
            assert name not in tables


def test_windows_data_source(model):
    assert model["defaultMode"]=="import"
    assert len(model["dataSources"])==1
    ds = model["dataSources"][0]
    assert ds["impersonationMode"]=="impersonateServiceAccount"
    assert "Provider=MSOLEDBSQL" in ds["connectionString"]
    assert "Initial Catalog=IM_DW" in ds["connectionString"]
    assert "Integrated Security=SSPI" in ds["connectionString"]
    assert "Password" not in ds["connectionString"]


def test_calendar(tables):
    cal=tables["Calendar"]
    assert cal["dataCategory"]=="Time"
    assert "DateKey > 0 AND FullDate IS NOT NULL" in cal["partitions"][0]["source"]["query"]
    assert [c["name"] for c in cal["columns"] if c.get("isKey")]==["FullDate"]
    assert next(c for c in cal["columns"] if c["name"]=="MonthName")["sortByColumn"]=="MonthNumber"


@pytest.mark.parametrize("table,date_key", list(PRIMARY_DATE.items()))
def test_primary_date_role(model,tables,table,date_key):
    rels = [r for r in model["relationships"]
            if r["fromTable"]==table and r["toTable"]=="Calendar" and r["isActive"]]
    assert len(rels)==1
    assert rels[0]["fromColumn"]==date_key
    assert "vw_ReportingContext" in tables[table]["partitions"][0]["source"]["query"]


def test_model_relationship_direction(model):
    for r in model["relationships"]:
        assert (r["fromCardinality"],r["toCardinality"],r["crossFilteringBehavior"]) == ("many","one","oneDirection")
        assert r["fromTable"] != r["toTable"]


def test_no_etl_metadata(tables):
    for t in tables.values():
        assert not ({"BatchID","RowHash","CreatedAtUTC","UpdatedAtUTC"} & {c["name"] for c in t["columns"]})


def test_explicit_measure_formats(tables):
    for t in tables.values():
        assert all(c["summarizeBy"]=="none" for c in t["columns"])
        for m in t.get("measures",[]):
            assert m["displayFolder"] and m["formatString"]
            if m["name"].endswith("%"):
                assert "%" in m["formatString"]


def test_nonadditive_kpis(tables):
    measures={m["name"]:m["expression"] for t in tables.values() for m in t.get("measures",[])}
    assert "SUMX" in measures["Productive Ideal Minutes"]
    assert measures["OEE %"]=="DIVIDE([Productive Ideal Minutes], [OEE Planned Minutes])"
    assert "OTIFStatus" in measures["OTIF Passed Orders"]
    assert "REMOVEFILTERS" in measures["Latest Snapshot Key"]
    assert "LastSnapshot" in measures["Inventory Value LKR"]
    assert "HASONEVALUE" in measures["Consumed Quantity"]
    assert "ISFILTERED" in measures["Operating Profit LKR"]
    assert "DATESYTD" in measures["Revenue YTD LKR"]
    assert "SAMEPERIODLASTYEAR" in measures["Revenue Prior Year LKR"]
    assert "USERELATIONSHIP" in measures["Shipments by Arrival Date"]


@pytest.mark.parametrize("typ,scale,expected",[("int",0,"int64"),("bit",0,"boolean"),("date",0,"dateTime"),("decimal",2,"decimal"),("decimal",6,"double"),("nvarchar",0,"string")])
def test_type_mapping(typ,scale,expected):
    assert dtype({"data_type":typ,"column_name":"x","scale":scale})==expected
