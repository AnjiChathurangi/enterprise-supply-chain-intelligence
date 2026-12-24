"""Tests for dependency-aware ERP table loading."""

import pytest

from src.database.dependency_resolver import (
    build_dependency_graph,
    resolve_loading_order,
)

from src.database.table_registry import TABLE_SCHEMAS


def test_dependency_graph_contains_all_tables():

    graph = build_dependency_graph([])

    assert set(graph) == set(TABLE_SCHEMAS)

    assert len(graph) == 33


def test_foreign_key_dependency():

    relationships = [
        (
            "procurement",
            "purchase_orders",
            "master",
            "suppliers",
        )
    ]

    graph = build_dependency_graph(relationships)

    assert "suppliers" in graph["purchase_orders"]


def test_parent_loaded_before_child():

    graph = {
        "suppliers": set(),
        "purchase_orders": {"suppliers"},
        "purchase_order_items": {"purchase_orders"},
    }

    order = resolve_loading_order(graph)

    assert order.index("suppliers") < order.index(
        "purchase_orders"
    )

    assert order.index("purchase_orders") < order.index(
        "purchase_order_items"
    )


def test_multiple_dependencies():

    graph = {
        "suppliers": set(),
        "warehouses": set(),
        "purchase_orders": {
            "suppliers",
            "warehouses",
        },
    }

    order = resolve_loading_order(graph)

    assert order.index("suppliers") < order.index(
        "purchase_orders"
    )

    assert order.index("warehouses") < order.index(
        "purchase_orders"
    )


def test_circular_dependencies():

    graph = {
        "table_a": {"table_b"},
        "table_b": {"table_a"},
    }

    with pytest.raises(
        ValueError,
        match="Circular database dependencies",
    ):

        resolve_loading_order(graph)


def test_unknown_table_rejected():

    relationships = [
        (
            "procurement",
            "purchase_orders",
            "master",
            "unknown_table",
        )
    ]

    with pytest.raises(
        ValueError,
        match="Unknown parent table",
    ):

        build_dependency_graph(relationships)