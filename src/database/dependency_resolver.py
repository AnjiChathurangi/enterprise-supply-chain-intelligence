"""Resolve operational table loading dependencies."""

from graphlib import TopologicalSorter, CycleError

from src.database.table_registry import TABLE_SCHEMAS


def build_dependency_graph(foreign_keys):
    """Build a table dependency graph from foreign key relationships."""

    graph = {
        table: set()
        for table in TABLE_SCHEMAS
    }

    for child_schema, child_table, parent_schema, parent_table in foreign_keys:

        if TABLE_SCHEMAS.get(child_table) != child_schema:
            raise ValueError(
                f"Unknown child table: {child_schema}.{child_table}"
            )

        if TABLE_SCHEMAS.get(parent_table) != parent_schema:
            raise ValueError(
                f"Unknown parent table: {parent_schema}.{parent_table}"
            )

        graph[child_table].add(parent_table)

    return graph


def resolve_loading_order(graph):
    """Return a dependency-safe table loading sequence."""

    try:

        sorter = TopologicalSorter(graph)

        return list(sorter.static_order())

    except CycleError as exc:

        raise ValueError(
            "Circular database dependencies detected."
        ) from exc


def get_foreign_key_relationships(connection):
    """Retrieve actual foreign key relationships from SQL Server."""

    query = """
        SELECT DISTINCT
            cs.name AS child_schema,
            ct.name AS child_table,
            ps.name AS parent_schema,
            pt.name AS parent_table
        FROM sys.foreign_keys AS fk
        INNER JOIN sys.tables AS ct
            ON fk.parent_object_id = ct.object_id
        INNER JOIN sys.schemas AS cs
            ON ct.schema_id = cs.schema_id
        INNER JOIN sys.tables AS pt
            ON fk.referenced_object_id = pt.object_id
        INNER JOIN sys.schemas AS ps
            ON pt.schema_id = ps.schema_id
        ORDER BY
            child_schema,
            child_table,
            parent_schema,
            parent_table;
    """

    cursor = connection.cursor()

    try:

        cursor.execute(query)

        return [
            tuple(row)
            for row in cursor.fetchall()
        ]

    finally:
        cursor.close()


def get_table_loading_order(connection):
    """Determine loading order using live database metadata."""

    relationships = get_foreign_key_relationships(connection)

    graph = build_dependency_graph(relationships)

    loading_order = resolve_loading_order(graph)

    if set(loading_order) != set(TABLE_SCHEMAS):
        raise ValueError(
            "Loading order does not match the ERP table registry."
        )

    return loading_order