import pytest

from src.semantic.build_security_roles import (
    FACTORY_ROLES,
    RESTRICTED_TABLES,
    SHARED_TABLES,
    load_model,
    build_roles,
    build_factory_role,
    build_role_command,
    validate_security_coverage,
)


def test_security_coverage():

    model = load_model()

    direct_tables = validate_security_coverage(model)

    assert len(direct_tables) == 18


def test_total_roles():

    roles, _ = build_roles()

    assert len(roles) == 4


def test_unique_role_names():

    roles, _ = build_roles()

    names = [role["name"] for role in roles]

    assert len(names) == len(set(names))


def test_all_roles_read_only():

    roles, _ = build_roles()

    assert all(

        role["modelPermission"] == "read"

        for role in roles

    )


def test_executive_unrestricted():

    roles, _ = build_roles()

    executive = next(

        role for role in roles

        if role["name"] == "ExecutiveManagement"

    )

    assert executive["tablePermissions"] == []


@pytest.mark.parametrize(
    "role_name,factory_id",
    FACTORY_ROLES.items()
)
def test_factory_filters(role_name, factory_id):

    role = build_factory_role(
        role_name,
        factory_id
    )

    permissions = {

        permission["name"]:
            permission["filterExpression"]

        for permission in role["tablePermissions"]

    }

    for table in [
        "Factory",
        "Warehouse",
        "ProductionLine"
    ]:

        assert permissions[table] == (
            f"'{table}'[FactoryID] "
            f'= "{factory_id}"'
        )


@pytest.mark.parametrize(
    "role_name,factory_id",
    FACTORY_ROLES.items()
)
def test_restricted_tables(role_name, factory_id):

    role = build_factory_role(
        role_name,
        factory_id
    )

    permissions = {

        permission["name"]:
            permission["filterExpression"]

        for permission in role["tablePermissions"]

    }

    for table in RESTRICTED_TABLES:

        assert permissions[table] == "FALSE()"


@pytest.mark.parametrize(
    "role_name,factory_id",
    FACTORY_ROLES.items()
)
def test_shared_tables(role_name, factory_id):

    role = build_factory_role(
        role_name,
        factory_id
    )

    filtered_tables = {

        permission["name"]

        for permission in role["tablePermissions"]

    }

    assert not (
        filtered_tables & SHARED_TABLES
    )


def test_tmsl_role_command():

    role = build_factory_role(
        "BiyagamaManager",
        "FAC001"
    )

    command = build_role_command(role)

    assert command["createOrReplace"]["object"] == {

        "database": "IM_Semantic",

        "role": "BiyagamaManager",

    }

    assert (
        command["createOrReplace"]["role"] == role
    )


def test_unclassified_table_rejected():

    model = load_model()

    model["tables"].append({

        "name": "UnclassifiedTestTable",

        "columns": [],

    })

    with pytest.raises(
        ValueError,
        match="Unclassified security tables"
    ):

        validate_security_coverage(model)


def test_missing_factory_column_rejected():

    model = load_model()

    warehouse = next(

        table for table in model["tables"]

        if table["name"] == "Warehouse"

    )

    warehouse["columns"] = [

        column for column in warehouse["columns"]

        if column["name"] != "FactoryID"

    ]

    with pytest.raises(
        ValueError,
        match="no FactoryID column"
    ):

        validate_security_coverage(model)
        