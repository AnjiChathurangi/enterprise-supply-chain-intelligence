import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

SEMANTIC_DIR = PROJECT_ROOT / "semantic" / "ssas"

MODEL_PATH = SEMANTIC_DIR / "01_create_model.json"

DATABASE_NAME = "IM_Semantic"


# ==========================================
# 01. SECURITY ROLE CONFIGURATION
# ==========================================

FACTORY_ROLES = {
    "BiyagamaManager": "FAC001",
    "KatunayakeManager": "FAC002",
    "KoggalaManager": "FAC003",
}


RESTRICTED_TABLES = {
    "SalesOrder",
    "Order Fulfillment",
    "SupplierMaterial",
    "BillOfMaterials",
}


SHARED_TABLES = {
    "Currency",
    "Customer",
    "Calendar",
    "DefectCategory",
    "Department",
    "ExpenseCategory",
    "Geography",
    "InspectionType",
    "Item",
    "Material",
    "MovementType",
    "Product",
    "Supplier",
    "TransportMode",
    "ExchangeRate",
    "Reporting Context",
}


# ==========================================
# 02. LOAD SEMANTIC MODEL
# ==========================================

def load_model():

    with MODEL_PATH.open(
        "r",
        encoding="utf-8"
    ) as file:

        definition = json.load(file)

    return definition["create"]["database"]["model"]


# ==========================================
# 03. IDENTIFY FACTORY RELATIONSHIPS
# ==========================================

def get_factory_related_tables(model):

    return {
        relationship["fromTable"]

        for relationship in model["relationships"]

        if relationship["toTable"] == "Factory"

        and relationship.get("isActive", True)

        and relationship.get(
            "crossFilteringBehavior",
            "oneDirection"
        ) == "oneDirection"

        and relationship.get(
            "toCardinality",
            "one"
        ) == "one"
    }


# ==========================================
# 04. VALIDATE SECURITY COVERAGE
# ==========================================

def validate_security_coverage(model):

    tables = {
        table["name"]: table
        for table in model["tables"]
    }

    direct_tables = get_factory_related_tables(model)

    explicitly_filtered = {
        "Factory",
        "Warehouse",
        "ProductionLine",
    }

    groups = [
        direct_tables,
        explicitly_filtered,
        RESTRICTED_TABLES,
        SHARED_TABLES,
    ]

    covered_tables = set().union(*groups)

    missing_tables = set(tables) - covered_tables

    unexpected_tables = covered_tables - set(tables)

    if missing_tables:
        raise ValueError(
            f"Unclassified security tables: "
            f"{sorted(missing_tables)}"
        )

    if unexpected_tables:
        raise ValueError(
            f"Unknown security tables: "
            f"{sorted(unexpected_tables)}"
        )

    for index, group in enumerate(groups):

        for other_group in groups[index + 1:]:

            overlap = group & other_group

            if overlap:
                raise ValueError(
                    f"Overlapping security rules: {overlap}"
                )

    for table_name in explicitly_filtered:

        columns = {
            column["name"]

            for column in tables[table_name]["columns"]
        }

        if "FactoryID" not in columns:

            raise ValueError(
                f"{table_name} has no FactoryID column."
            )

    return direct_tables


# ==========================================
# 05. CREATE EXECUTIVE ROLE
# ==========================================

def build_executive_role():

    return {
        "name": "ExecutiveManagement",

        "description": (
            "Read-only access to all enterprise "
            "analytical data."
        ),

        "modelPermission": "read",

        "tablePermissions": [],
    }


# ==========================================
# 06. CREATE FACTORY MANAGER ROLE
# ==========================================

def build_factory_role(role_name, factory_id):

    table_permissions = []

    for table_name in [
        "Factory",
        "Warehouse",
        "ProductionLine",
    ]:

        table_permissions.append({

            "name": table_name,

            "filterExpression": (
                f"'{table_name}'[FactoryID] "
                f'= "{factory_id}"'
            ),

        })

    for table_name in sorted(RESTRICTED_TABLES):

        table_permissions.append({

            "name": table_name,

            "filterExpression": "FALSE()",

        })

    return {

        "name": role_name,

        "description": (
            f"Read-only factory-level access "
            f"restricted to {factory_id}."
        ),

        "modelPermission": "read",

        "tablePermissions": table_permissions,

    }


# ==========================================
# 07. BUILD ALL SECURITY ROLES
# ==========================================

def build_roles():

    model = load_model()

    direct_tables = validate_security_coverage(model)

    roles = [build_executive_role()]

    for role_name, factory_id in FACTORY_ROLES.items():

        roles.append(
            build_factory_role(
                role_name,
                factory_id
            )
        )

    return roles, direct_tables


# ==========================================
# 08. GENERATE TMSL DEPLOYMENT COMMANDS
# ==========================================

def build_role_command(role):

    return {

        "createOrReplace": {

            "object": {

                "database": DATABASE_NAME,

                "role": role["name"],

            },

            "role": role,

        }

    }


# ==========================================
# 09. EXPORT SECURITY DEFINITIONS
# ==========================================

def main():

    roles, direct_tables = build_roles()

    SEMANTIC_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = (
        SEMANTIC_DIR / "04_create_security_roles.json"
    )

    command = {

        "sequence": {

            "operations": [

                build_role_command(role)

                for role in roles

            ]

        }

    }

    with output_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            command,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("=" * 55)

    print("IM APPAREL MANUFACTURING")

    print("SSAS SECURITY ROLE GENERATION")

    print("=" * 55)

    print(f"Security roles: {len(roles)}")

    print(
        f"Factory-related tables: "
        f"{len(direct_tables)}"
    )

    print(
        f"Explicitly restricted tables: "
        f"{len(RESTRICTED_TABLES)}"
    )

    print(
        f"Shared tables: "
        f"{len(SHARED_TABLES)}"
    )

    print("\nGenerated roles:")

    for role in roles:

        print(f"  {role['name']}")

    print("\nSecurity coverage: PASS")

    print(f"Output: {output_path}")


if __name__ == "__main__":

    main()