"""Parameterized access to operational reporting procedures."""

from datetime import date

import pandas as pd

from src.config.settings import START_DATE, END_DATE
from src.database.connection import database_connection


PROCEDURE_REGISTRY = {

    "supplier": (
        "reporting.usp_supplier_performance",
        3,
    ),

    "inventory": (
        "reporting.usp_material_replenishment",
        3,
    ),

    "production": (
        "reporting.usp_production_performance",
        4,
    ),

    "customer": (
        "reporting.usp_customer_performance",
        4,
    ),

    "finance": (
        "reporting.usp_financial_performance",
        2,
    ),

}


def execute_procedure(
    procedure_key: str,
    parameters: tuple = (),
) -> pd.DataFrame:
    """Execute an approved reporting procedure."""

    if procedure_key not in PROCEDURE_REGISTRY:

        raise ValueError(
            f"Unsupported procedure: {procedure_key}"
        )

    procedure_name, expected_count = (
        PROCEDURE_REGISTRY[procedure_key]
    )

    if len(parameters) != expected_count:

        raise ValueError(
            f"{procedure_key} requires "
            f"{expected_count} parameters."
        )

    placeholders = ", ".join(
        "?" for _ in parameters
    )

    query = (
        f"EXEC {procedure_name} {placeholders};"
    )

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            cursor.execute(
                query,
                parameters,
            )

            if cursor.description is None:

                raise RuntimeError(
                    "Procedure returned no result set."
                )

            columns = [
                column[0]
                for column in cursor.description
            ]

            records = [
                tuple(row)
                for row in cursor.fetchall()
            ]

            return pd.DataFrame.from_records(
                records,
                columns=columns,
            )

        finally:

            cursor.close()


class ReportingProcedureService:
    """Business-facing operational reporting interface."""

    def supplier_performance(
        self,
        start_date: date = START_DATE,
        end_date: date = END_DATE,
        supplier_id: str | None = None,
    ) -> pd.DataFrame:

        return execute_procedure(
            "supplier",
            (
                start_date,
                end_date,
                supplier_id,
            ),
        )

    def material_replenishment(
        self,
        warehouse_id: str | None = None,
        material_id: str | None = None,
        only_reorder_required: bool = False,
    ) -> pd.DataFrame:

        return execute_procedure(
            "inventory",
            (
                warehouse_id,
                material_id,
                only_reorder_required,
            ),
        )

    def production_performance(
        self,
        start_date: date = START_DATE,
        end_date: date = END_DATE,
        factory_id: str | None = None,
        line_id: str | None = None,
    ) -> pd.DataFrame:

        return execute_procedure(
            "production",
            (
                start_date,
                end_date,
                factory_id,
                line_id,
            ),
        )

    def customer_performance(
        self,
        start_date: date = START_DATE,
        end_date: date = END_DATE,
        customer_id: str | None = None,
        country: str | None = None,
    ) -> pd.DataFrame:

        return execute_procedure(
            "customer",
            (
                start_date,
                end_date,
                customer_id,
                country,
            ),
        )

    def financial_performance(
        self,
        start_date: date = START_DATE,
        end_date: date = END_DATE,
    ) -> pd.DataFrame:

        return execute_procedure(
            "finance",
            (
                start_date,
                end_date,
            ),
        )


def main():

    service = ReportingProcedureService()

    suppliers = service.supplier_performance()

    inventory = service.material_replenishment()

    production = service.production_performance()

    customers = service.customer_performance()

    finance = service.financial_performance()

    print("\nREPORTING PROCEDURE SERVICE")

    print("-" * 50)

    print(f"Suppliers: {len(suppliers):,}")

    print(f"Inventory positions: {len(inventory):,}")

    print(f"Production lines: {len(production):,}")

    print(f"Customers: {len(customers):,}")

    print(f"Financial summaries: {len(finance):,}")

    print("-" * 50)

    print(
        "Revenue: LKR "
        f"{finance.iloc[0]['revenue_lkr']:,.2f}"
    )

    print(
        "Gross profit: LKR "
        f"{finance.iloc[0]['gross_profit_lkr']:,.2f}"
    )

    print(
        "Operating profit: LKR "
        f"{finance.iloc[0]['operating_profit_lkr']:,.2f}"
    )

    print("\nStored procedure service: SUCCESS")


if __name__ == "__main__":

    main()