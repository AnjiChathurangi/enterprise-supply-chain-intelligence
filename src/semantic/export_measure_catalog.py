import json
import csv

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = (
    PROJECT_ROOT
    / "semantic"
    / "ssas"
    / "01_create_model.json"
)

OUTPUT_PATH = (
    PROJECT_ROOT
    / "reports"
    / "powerbi"
    / "dax"
    / "measure_catalog.csv"
)


def export_measure_catalog():

    with MODEL_PATH.open(
        "r",
        encoding="utf-8"
    ) as file:

        definition = json.load(file)

    model = definition["create"]["database"]["model"]

    records = []

    for table in model["tables"]:

        for measure in table.get("measures", []):

            expression = measure.get("expression", "")

            if isinstance(expression, list):

                expression = "\n".join(expression)

            records.append({

                "table": table["name"],

                "measure": measure["name"],

                "display_folder": measure.get(
                    "displayFolder", ""
                ),

                "format_string": measure.get(
                    "formatString", ""
                ),

                "description": measure.get(
                    "description", ""
                ),

                "expression": expression,

            })

    records.sort(
        key=lambda row: (
            row["table"],
            row["display_folder"],
            row["measure"]
        )
    )

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with OUTPUT_PATH.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(

            file,

            fieldnames=[
                "table",
                "measure",
                "display_folder",
                "format_string",
                "description",
                "expression",
            ]

        )

        writer.writeheader()

        writer.writerows(records)

    print("=" * 60)

    print("IM APPAREL — SEMANTIC MEASURE CATALOG")

    print("=" * 60)

    print(f"Total measures: {len(records)}")

    print(f"Output: {OUTPUT_PATH}")

    print("\nAvailable measures:\n")

    for record in records:

        print(
            f"{record['table']} | "
            f"{record['measure']}"
        )


if __name__ == "__main__":

    export_measure_catalog()