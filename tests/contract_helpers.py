"""Validate real responses against the original file, not FastAPI's generated schema."""

from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker

CONTRACT = yaml.safe_load(
    (Path(__file__).resolve().parents[1] / "openapi.yaml").read_text(encoding="utf-8")
)


def assert_response_schema(response, path: str, method: str) -> None:
    operation = CONTRACT["paths"][path][method]
    definition = operation["responses"][str(response.status_code)]
    if "$ref" in definition:
        definition = CONTRACT["components"]["responses"][
            definition["$ref"].split("/")[-1]
        ]
    schema = definition["content"]["application/json"]["schema"]
    Draft202012Validator(
        {**schema, "components": CONTRACT["components"]},
        format_checker=FormatChecker(),
    ).validate(response.json())
