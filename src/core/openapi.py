from pathlib import Path

import yaml
from fastapi import FastAPI


def configure_openapi(app: FastAPI) -> None:
    contract_path = Path(__file__).resolve().parents[2] / "openapi.yaml"

    with contract_path.open(encoding="utf-8") as file:
        contract = yaml.safe_load(file)

    generated = app.openapi()

    methods = {
        "get",
        "post",
        "put",
        "patch",
        "delete",
        "head",
        "options",
        "trace",
    }

    def operations(document):
        return {
            (
                path.removeprefix("/api/v1"),
                method,
                operation.get("operationId"),
            )
            for path, items in document["paths"].items()
            for method, operation in items.items()
            if method in methods
        }

    expected = operations(contract)
    actual = operations(generated)

    if expected != actual:
        raise RuntimeError(
            f"OpenAPI operation mismatch: "
            f"missing={expected - actual}, "
            f"extra={actual - expected}"
        )

    app.state.generated_openapi = generated

    def contract_openapi():
        return contract

    app.openapi = contract_openapi

    @app.get(
        "/openapi-generated.json",
        include_in_schema=False,
    )
    async def generated_openapi():
        return app.state.generated_openapi
