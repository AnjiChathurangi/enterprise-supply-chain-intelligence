"""Orchestrate the complete enterprise ERP transaction simulation."""

from datetime import date, timedelta
from math import ceil

import pandas as pd

from src.config.settings import (
    START_DATE,
    END_DATE,
    RAW_DATA_DIR,
    COMPANY_NAME,
)

from src.data_generation.exchange_rates import (
    generate_exchange_rates,
    build_exchange_rate_lookup,
)

from src.data_generation.inventory import InventoryLedger

from src.data_generation.procurement import ProcurementEngine
from src.data_generation.quality import QualityEngine
from src.data_generation.production import ProductionEngine
from src.data_generation.sales import SalesEngine
from src.data_generation.logistics import LogisticsEngine

from src.data_generation.finance import generate_financial_data

from src.data_generation.inventory_planning import (
    BASE_DAILY_PRODUCT_DEMAND,
    generate_inventory_policies,
    calculate_replenishment_quantity,
)


MASTER_TABLES = (
    "factories",
    "warehouses",
    "production_lines",
    "suppliers",
    "customers",
    "products",
    "materials",
    "supplier_materials",
    "bill_of_materials",
)

FINISHED_GOODS_BUFFER_DAYS = 2
OPENING_RAW_STOCK_FACTOR = 0.80


class TransactionSimulator:
    """Coordinate all ERP business processes chronologically."""

    def __init__(self):

        master_dir = RAW_DATA_DIR / "master"

        self.master = {
            name: pd.read_csv(master_dir / f"{name}.csv")
            for name in MASTER_TABLES
        }

        self.inventory = InventoryLedger()

        self.exchange_rates = generate_exchange_rates()

        self.exchange_rate_lookup = (
            build_exchange_rate_lookup(
                self.exchange_rates
            )
        )

        self.quality = QualityEngine()

        self.procurement = ProcurementEngine(
            suppliers=self.master["suppliers"],
            materials=self.master["materials"],
            supplier_materials=self.master[
                "supplier_materials"
            ],
            exchange_rate_lookup=self.exchange_rate_lookup,
            inventory=self.inventory,
        )

        self.production = ProductionEngine(
            products=self.master["products"],
            materials=self.master["materials"],
            bill_of_materials=self.master[
                "bill_of_materials"
            ],
            production_lines=self.master[
                "production_lines"
            ],
            warehouses=self.master["warehouses"],
            inventory=self.inventory,
            quality=self.quality,
        )

        self.sales = SalesEngine(
            customers=self.master["customers"],
            products=self.master["products"],
            exchange_rate_lookup=self.exchange_rate_lookup,
        )

        self.logistics = LogisticsEngine(
            sales=self.sales,
            inventory=self.inventory,
            warehouses=self.master["warehouses"],
        )

        self.inventory_policies = (
            generate_inventory_policies(
                factories=self.master["factories"],
                warehouses=self.master["warehouses"],
                products=self.master["products"],
                materials=self.master["materials"],
                bill_of_materials=self.master[
                    "bill_of_materials"
                ],
                supplier_materials=self.master[
                    "supplier_materials"
                ],
            )
        )

        self.active_policies = (
            self.inventory_policies.loc[
                self.inventory_policies["policy_status"]
                == "Active"
            ].to_dict("records")
        )

        self.warehouse_factories = (
            self.master["warehouses"]
            .set_index("warehouse_id")["factory_id"]
            .to_dict()
        )

        self.finished_warehouses = (
            self.logistics.finished_warehouses
        )

        self.product_ids = (
            self.master["products"]["product_id"].tolist()
        )

        self.line_ids = (
            self.master["production_lines"][
                "line_id"
            ].tolist()
        )

        product_weights = (
            self.master["products"]
            .set_index("product_id")["demand_weight"]
        )

        self.finished_goods_targets = (
            product_weights
            / product_weights.sum()
            * BASE_DAILY_PRODUCT_DEMAND
            * FINISHED_GOODS_BUFFER_DAYS
        ).apply(ceil).to_dict()

        self.processed_days = 0
        self.simulation_end_date = None

    def initialize_inventory(self) -> None:
        """Create opening raw material and finished goods balances."""

        for policy in self.active_policies:

            material_id = policy["material_id"]

            material = self.production.materials[
                material_id
            ]

            quantity = (
                policy["target_stock"]
                * OPENING_RAW_STOCK_FACTOR
            )

            if policy["unit_of_measure"] == "PCS":
                quantity = ceil(quantity)
            else:
                quantity = round(quantity, 3)

            if quantity <= 0:
                continue

            self.inventory.record_movement(
                movement_date=START_DATE,
                warehouse_id=policy["warehouse_id"],
                item_type="MATERIAL",
                item_id=material_id,
                movement_type="OPENING_BALANCE",
                quantity=quantity,
                reference_type="OPENING_BALANCE",
                reference_id="OPENING_2023",
                unit_cost_lkr=material[
                    "standard_unit_cost_lkr"
                ],
            )

        for warehouse_id in self.finished_warehouses:

            for product_id in self.product_ids:

                product = self.production.products[
                    product_id
                ]

                quantity = ceil(
                    self.finished_goods_targets[
                        product_id
                    ]
                    / len(self.finished_warehouses)
                )

                self.inventory.record_movement(
                    movement_date=START_DATE,
                    warehouse_id=warehouse_id,
                    item_type="PRODUCT",
                    item_id=product_id,
                    movement_type="OPENING_BALANCE",
                    quantity=quantity,
                    reference_type="OPENING_BALANCE",
                    reference_id="OPENING_2023",
                    unit_cost_lkr=product[
                        "standard_unit_cost_lkr"
                    ],
                )

    def process_incoming_materials(
        self,
        current_date: date,
    ) -> None:
        """Process procurement receipts and related quality inspections."""

        previous_count = len(
            self.procurement.goods_receipt_items
        )

        self.procurement.process_receipts(current_date)

        new_items = (
            self.procurement.goods_receipt_items[
                previous_count:
            ]
        )

        if not new_items:
            return

        new_receipts = (
            self.procurement.goods_receipts[
                -len(new_items):
            ]
        )

        receipt_lookup = {
            receipt["grn_id"]: receipt
            for receipt in new_receipts
        }

        for item in new_items:

            receipt = receipt_lookup[item["grn_id"]]

            factory_id = self.warehouse_factories[
                receipt["warehouse_id"]
            ]

            self.quality.record_inspection(
                inspection_date=current_date,
                inspection_type="Incoming Material",
                reference_id=item["grn_item_id"],
                factory_id=factory_id,
                item_id=item["material_id"],
                inspected_quantity=item[
                    "received_quantity"
                ],
                rejected_quantity=item[
                    "rejected_quantity"
                ],
                unit_of_measure=item["unit_of_measure"],
            )

    def get_finished_goods_stock(
        self,
        product_id: str,
    ) -> int:
        """Calculate total available product stock across warehouses."""

        return int(
            sum(
                self.inventory.get_quantity(
                    warehouse_id,
                    "PRODUCT",
                    product_id,
                )
                for warehouse_id
                in self.finished_warehouses
            )
        )

    def plan_daily_production(
        self,
        current_date: date,
    ) -> None:
        """Allocate production lines according to demand and availability."""

        if current_date.weekday() >= 5:
            return

        open_demand = self.sales.get_open_demand()

        for line_id in self.line_ids:

            line = self.production.lines[line_id]

            factory_id = line["factory_id"]

            raw_warehouse = self.production.warehouses[
                (factory_id, "Raw Materials")
            ]

            requirements = []

            for product_id in self.product_ids:

                outstanding = open_demand.get(
                    product_id, 0
                )

                available = (
                    self.get_finished_goods_stock(
                        product_id
                    )
                )

                target = self.finished_goods_targets[
                    product_id
                ]

                required = max(
                    0,
                    outstanding + target - available,
                )

                if required == 0:
                    continue

                # Prioritize uncovered customer demand.
                uncovered_demand = max(
                    0,
                    outstanding - available,
                )

                priority = (
                    2 * uncovered_demand + required
                )

                material_capacity = (
                    self.production
                    .get_material_limited_capacity(
                        raw_warehouse,
                        product_id,
                    )
                )

                requirements.append((
                    material_capacity > 0,
                    priority,
                    product_id,
                    required,
                ))

            if not requirements:
                continue

            # Prefer feasible products, then urgent demand.
            selected = max(requirements)

            _, _, product_id, required = selected

            product = self.production.products[
                product_id
            ]

            planned_minutes = (
                line["shifts_per_day"]
                * line["shift_duration_minutes"]
            )

            nominal_capacity = max(
                1,
                int(
                    planned_minutes
                    * line["target_efficiency"]
                    / product["ideal_cycle_time_minutes"]
                ),
            )

            planned_quantity = min(
                required,
                nominal_capacity,
            )

            self.production.execute_production(
                production_date=current_date,
                line_id=line_id,
                product_id=product_id,
                planned_quantity=planned_quantity,
            )

    def review_inventory(
        self,
        current_date: date,
    ) -> int:
        """Generate replenishment orders from inventory policies."""

        orders_created = 0

        for policy in self.active_policies:

            warehouse_id = policy["warehouse_id"]
            material_id = policy["material_id"]

            on_hand = self.inventory.get_quantity(
                warehouse_id,
                "MATERIAL",
                material_id,
            )

            incoming = self.procurement.get_open_quantity(
                warehouse_id,
                material_id,
            )

            quantity = calculate_replenishment_quantity(
                policy=policy,
                on_hand_quantity=on_hand,
                open_purchase_quantity=incoming,
            )

            if quantity <= 0:
                continue

            self.procurement.create_purchase_order(
                order_date=current_date,
                warehouse_id=warehouse_id,
                material_id=material_id,
                required_quantity=quantity,
            )

            orders_created += 1

        return orders_created

    def run(
        self,
        end_date: date = END_DATE,
        verbose: bool = True,
    ) -> dict[str, pd.DataFrame]:
        """Run the chronological ERP simulation."""

        if self.processed_days > 0:
            raise RuntimeError(
                "Create a new simulator instance before rerunning."
            )

        if not START_DATE <= end_date <= END_DATE:
            raise ValueError(
                "End date is outside the simulation period."
            )

        self.initialize_inventory()

        current_date = START_DATE

        while current_date <= end_date:

            self.process_incoming_materials(current_date)

            self.logistics.process_deliveries(
                current_date
            )

            self.sales.generate_daily_demand(
                current_date
            )

            self.plan_daily_production(current_date)

            self.logistics.fulfill_open_orders(
                current_date
            )

            self.review_inventory(current_date)

            next_date = (
                current_date + timedelta(days=1)
            )

            is_month_end = (
                next_date.month != current_date.month
            )

            # Weekly snapshots plus month-end and final balances.
            if (
                current_date.weekday() == 6
                or is_month_end
                or current_date == end_date
            ):

                self.inventory.capture_snapshot(
                    current_date
                )

            self.processed_days += 1

            if verbose and is_month_end:

                print(
                    f"{current_date:%Y-%m} | "
                    f"Days: {self.processed_days:>4} | "
                    f"POs: {len(self.procurement.purchase_orders):>6} | "
                    f"Production: {len(self.production.orders):>6} | "
                    f"Sales: {len(self.sales.orders):>6}"
                )

            current_date = next_date

        self.simulation_end_date = end_date

        return self.collect_tables()

    def collect_tables(self) -> dict[str, pd.DataFrame]:
        """Collect the complete operational dataset."""

        if self.simulation_end_date is None:
            raise RuntimeError(
                "Run the simulation before collecting tables."
            )

        end_date = self.simulation_end_date

        financial_tables = generate_financial_data(
            self.master["factories"]
        )

        budgets = financial_tables["department_budgets"]
        expenses = financial_tables["operating_expenses"]

        return {
            **self.master,

            "exchange_rates": self.exchange_rates.loc[
                self.exchange_rates["rate_date"] <= end_date
            ].reset_index(drop=True),

            "inventory_policies": self.inventory_policies,

            "inventory_movements": (
                self.inventory.movements_dataframe()
            ),

            "inventory_snapshots": (
                self.inventory.snapshots_dataframe()
            ),

            **self.procurement.to_dataframes(),

            **self.quality.to_dataframes(),

            **self.production.to_dataframes(),

            **self.sales.to_dataframes(),

            **self.logistics.to_dataframes(),

            "department_budgets": budgets.loc[
                budgets["budget_month"] <= end_date
            ].reset_index(drop=True),

            "operating_expenses": expenses.loc[
                expenses["expense_date"] <= end_date
            ].reset_index(drop=True),
        }


def export_transaction_tables(
    tables: dict[str, pd.DataFrame],
) -> None:
    """Export generated non-master ERP tables."""

    output_dir = RAW_DATA_DIR / "transactions"

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("\nGenerated ERP tables")
    print("-" * 75)

    for name, dataframe in tables.items():

        if name not in MASTER_TABLES:

            dataframe.to_csv(
                output_dir / f"{name}.csv",
                index=False,
                encoding="utf-8",
            )

        print(
            f"{name:<30} "
            f"{len(dataframe):>10,} records | "
            f"{len(dataframe.columns):>3} columns"
        )

    print("-" * 75)

    print(f"Total tables: {len(tables)}")

    print(
        "Total records: "
        f"{sum(len(df) for df in tables.values()):,}"
    )

    print(f"Transaction output: {output_dir}")


def main():

    print(f"\n{COMPANY_NAME}")
    print("Integrated ERP Transaction Simulation")

    print(
        f"Period: {START_DATE} to {END_DATE}\n"
    )

    simulator = TransactionSimulator()

    tables = simulator.run()

    export_transaction_tables(tables)

    print(
        f"\nSimulation completed: "
        f"{simulator.processed_days:,} calendar days."
    )


if __name__ == "__main__":
    main()
