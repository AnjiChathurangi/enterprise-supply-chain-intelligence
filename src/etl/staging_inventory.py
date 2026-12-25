"""Read-only staging validation and metadata contract for warehouse mappings."""

import json
from pathlib import Path

from src.config.settings import PROCESSED_DATA_DIR
from src.database.connection import get_connection
from src.database.table_registry import TABLE_SCHEMAS


def quote(name):
    """Quote a trusted SQL Server metadata identifier."""
    return "[" + name.replace("]", "]]") + "]"


def query(connection, sql, params=()):
    cursor = connection.cursor()
    try:
        cursor.execute(sql, tuple(params))
        names = [col[0] for col in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]
    finally:
        cursor.close()


def get_structure(connection, schemas):
    """Collect ordered column definitions, primary keys and FK relationships."""
    placeholders = ",".join("?" for _ in schemas)
    columns = query(connection, f"""
        SELECT s.name AS schema_name,t.name AS table_name,
               c.column_id,c.name AS column_name,TYPE_NAME(c.user_type_id) AS data_type,
               c.max_length,c.precision,c.scale,c.is_nullable,c.is_identity,c.is_computed,
               c.collation_name
        FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id
        JOIN sys.columns c ON t.object_id=c.object_id
        WHERE s.name IN ({placeholders})
        ORDER BY s.name,t.name,c.column_id;
    """, schemas)
    primary_keys = query(connection, f"""
        SELECT s.name AS schema_name,t.name AS table_name,
               c.name AS column_name,ic.key_ordinal
        FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id
        JOIN sys.indexes i ON i.object_id=t.object_id AND i.is_primary_key=1
        JOIN sys.index_columns ic ON i.object_id=ic.object_id AND i.index_id=ic.index_id
        JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
        WHERE s.name IN ({placeholders}) AND ic.key_ordinal>0
        ORDER BY s.name,t.name,ic.key_ordinal;
    """, schemas)
    foreign_keys = query(connection, f"""
        SELECT s.name AS schema_name,t.name AS table_name,f.name AS constraint_name,
               c.name AS column_name,rs.name AS referenced_schema,
               rt.name AS referenced_table,rc.name AS referenced_column,
               fc.constraint_column_id
        FROM sys.foreign_keys f
        JOIN sys.foreign_key_columns fc ON f.object_id=fc.constraint_object_id
        JOIN sys.tables t ON t.object_id=fc.parent_object_id
        JOIN sys.schemas s ON s.schema_id=t.schema_id
        JOIN sys.columns c ON c.object_id=t.object_id AND c.column_id=fc.parent_column_id
        JOIN sys.tables rt ON rt.object_id=fc.referenced_object_id
        JOIN sys.schemas rs ON rs.schema_id=rt.schema_id
        JOIN sys.columns rc ON rc.object_id=rt.object_id AND rc.column_id=fc.referenced_column_id
        WHERE s.name IN ({placeholders})
        ORDER BY s.name,t.name,f.name,fc.constraint_column_id;
    """, schemas)
    tables = {}
    for column in columns:
        key = f"{column['schema_name']}.{column['table_name']}"
        tables.setdefault(key, {"columns": [], "primary_key": [], "foreign_keys": []})
        tables[key]["columns"].append({
            k: v for k, v in column.items() if k not in {"schema_name", "table_name"}
        })
    for key in primary_keys:
        tables[f"{key['schema_name']}.{key['table_name']}"]["primary_key"].append(key["column_name"])
    for fk in foreign_keys:
        tables[f"{fk['schema_name']}.{fk['table_name']}"]["foreign_keys"].append({
            k: v for k, v in fk.items() if k not in {"schema_name", "table_name"}
        })
    return tables


def profile_source(dw, table_name, source_definition):
    """Read deterministic two-row examples and categorical domains from staging."""
    table = "staging." + quote(table_name)
    order = ",".join(quote(k) for k in source_definition["primary_key"])
    if not order:
        raise RuntimeError(f"No source primary key for {table_name}")
    columns = [c["column_name"] for c in source_definition["columns"]]
    selected = ",".join(quote(c) for c in columns)
    # The ERP is synthetic. Only these small examples, not full extracts, are exported.
    samples = query(dw, f"SELECT TOP (2) {selected} FROM {table} ORDER BY {order};")
    domains = {}
    date_ranges = {}
    for col in source_definition["columns"]:
        name = col["column_name"]
        n = name.lower()
        ident = quote(name)
        if any(token in n for token in (
            "status", "type", "category", "currency", "unit_of_measure",
            "rating", "direction", "version", "market", "segment", "mode", "department"
        )) and col["data_type"] in {"varchar", "nvarchar", "char", "nchar"}:
            domains[name] = [row["value"] for row in query(dw, f"""
                SELECT DISTINCT TOP (30) {ident} AS value
                FROM {table} ORDER BY {ident};
            """)]
        if col["data_type"] in {"date", "datetime", "datetime2", "smalldatetime"}:
            date_ranges[name] = query(dw, f"""
                SELECT MIN({ident}) AS minimum,MAX({ident}) AS maximum,
                       COUNT_BIG(*)-COUNT_BIG({ident}) AS null_records
                FROM {table};
            """)[0]
    return {"examples": samples, "categorical_values": domains, "date_ranges": date_ranges}


def main():
    if len(TABLE_SCHEMAS) != 33:
        raise RuntimeError("Source registry must contain the 33 operational tables.")
    erp = get_connection(database="IM_ERP", autocommit=True)
    try:
        dw = get_connection(database="IM_DW", autocommit=True)
        try:
            source = get_structure(erp, sorted(set(TABLE_SCHEMAS.values())))
            warehouse = get_structure(dw, ["dim", "fact", "ref", "etl"])
            staging = get_structure(dw, ["staging"])
            expected_stage = {f"staging.{name}" for name in TABLE_SCHEMAS}
            if set(staging) != expected_stage:
                raise RuntimeError(f"Staging registry mismatch: missing={expected_stage-set(staging)}, "
                                   f"extra={set(staging)-expected_stage}")
            # The shared ETL writer lock prevents a refresh during the inventory read.
            lock = query(dw, """
                DECLARE @result INT;
                EXEC @result=sys.sp_getapplock @Resource=N'IM_DW_ETL_WRITER',
                    @LockMode='Shared',@LockOwner='Session',@LockTimeout=10000;
                SELECT @result AS lock_result;
            """)[0]["lock_result"]
            if lock < 0:
                raise RuntimeError("ETL is currently writing. Retry after completion.")
            result = []
            profiles = {}
            source_sub = {}
            batch_ids = set()
            total_source = total_stage = 0
            for i, (table, schema) in enumerate(TABLE_SCHEMAS.items(), 1):
                key = f"{schema}.{table}"
                definition = source[key]
                source_sub[key] = definition
                source_count = query(erp, f"SELECT COUNT_BIG(*) AS n FROM {quote(schema)}.{quote(table)};")[0]["n"]
                stage_info = query(dw, f"""
                    SELECT COUNT_BIG(*) AS n, MIN(StagingBatchID) AS min_batch,
                           MAX(StagingBatchID) AS max_batch,
                           COUNT_BIG(StagingBatchID) AS batch_values
                    FROM staging.{quote(table)};
                """)[0]
                stage_count = stage_info["n"]
                if source_count != stage_count or stage_info["batch_values"] != stage_count:
                    raise RuntimeError(f"Staging count or batch metadata mismatch: {key}")
                if stage_count:
                    if stage_info["min_batch"] != stage_info["max_batch"]:
                        raise RuntimeError(f"Mixed staging batches in {table}")
                    batch_ids.add(stage_info["min_batch"])
                profiles[table] = profile_source(dw, table, definition)
                result.append({"source": key, "source_rows": source_count, "staged_rows": stage_count})
                total_source += source_count
                total_stage += stage_count
                print(f"[{i:02d}/33] {table:<30} {stage_count:>10,} PASS", flush=True)
            if len(batch_ids) != 1:
                raise RuntimeError(f"Expected one extract batch across nonempty staging tables, got {batch_ids}")
            batch_id = next(iter(batch_ids))
            batch = query(dw, """
                SELECT BatchID,BatchName,ExecutionStatus,RecordsExtracted,RecordsInserted,
                       StartedAtUTC,CompletedAtUTC FROM etl.BatchExecution WHERE BatchID=?;
            """, (batch_id,))
            if len(batch) != 1 or batch[0]["ExecutionStatus"] != "SUCCESS" or batch[0]["RecordsExtracted"] != total_source or batch[0]["RecordsInserted"] != total_stage:
                raise RuntimeError("Staging batch audit does not reconcile.")

            procedures = query(dw, """
                SELECT p.name,OBJECT_DEFINITION(p.object_id) AS definition
                FROM sys.procedures p JOIN sys.schemas s ON p.schema_id=s.schema_id
                WHERE s.name='etl' AND p.name IN
                   ('usp_UpsertDimension','usp_ResolveDimensionKey','usp_ValidateDimensionHistory')
                ORDER BY p.name;
            """)
            reference_indexes = query(dw, """
                SELECT s.name AS schema_name,t.name AS table_name,i.name AS index_name,
                       i.is_unique,i.has_filter,i.filter_definition,
                       c.name AS column_name,ic.key_ordinal
                FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id
                JOIN sys.indexes i ON i.object_id=t.object_id
                JOIN sys.index_columns ic ON i.object_id=ic.object_id AND i.index_id=ic.index_id
                JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
                WHERE s.name IN ('dim','fact','ref','etl') AND i.is_unique=1 AND ic.key_ordinal>0
                ORDER BY s.name,t.name,i.name,ic.key_ordinal;
            """)
            checks = query(dw, """
                SELECT s.name AS schema_name,t.name AS table_name,c.name,c.definition
                FROM sys.check_constraints c JOIN sys.tables t ON t.object_id=c.parent_object_id
                JOIN sys.schemas s ON t.schema_id=s.schema_id
                WHERE s.name IN ('dim','fact','ref','etl')
                ORDER BY s.name,t.name,c.name;
            """)
            out = Path(PROCESSED_DATA_DIR) / "etl"
            out.mkdir(parents=True, exist_ok=True)
            path = out / "etl_schema_contract.json"
            payload = {
                "batch": batch[0], "source_tables": source_sub,
                "warehouse_tables": warehouse, "source_profiles": profiles,
                "warehouse_unique_indexes": reference_indexes,
                "warehouse_check_constraints": checks,
                "scd_procedures": procedures,
                "reconciliation": result,
                "summary": {"tables": len(result), "source_records": total_source,
                            "staged_records": total_stage, "record_difference": total_stage-total_source},
            }
            path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
            print(f"\nStaging batch: {batch_id}")
            print(f"Tables:       {len(result)}")
            print(f"Source rows:  {total_source:,}")
            print(f"Staged rows:  {total_stage:,}")
            print(f"Difference:   {total_stage-total_source:,}")
            print("STAGING VALIDATION: PASS")
            print(f"Schema contract: {path.resolve()}")
        finally:
            # Session-owned application lock releases on connection close.
            dw.close()
    finally:
        erp.close()


if __name__ == "__main__":
    main()
