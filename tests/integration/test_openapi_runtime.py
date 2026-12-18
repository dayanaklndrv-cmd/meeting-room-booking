import pytest

from tests.contract_helpers import CONTRACT, assert_response_schema

pytestmark = pytest.mark.asyncio


async def test_generated_operations_not_just_published_yaml(api_client):
    response = await api_client.get("/openapi-generated.json")
    assert response.status_code == 200
    generated = response.json()
    methods = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}
    expected = {
        (f"/api/v1{path}", method): operation
        for path, item in CONTRACT["paths"].items()
        for method, operation in item.items()
        if method in methods
    }
    actual = {
        (path, method): operation
        for path, item in generated["paths"].items()
        for method, operation in item.items()
        if method in methods
    }
    assert expected.keys() == actual.keys()
    for key, operation in expected.items():
        assert operation["operationId"] == actual[key]["operationId"]
        assert bool(operation.get("security", CONTRACT.get("security"))) == bool(
            actual[key].get("security")
        )
        assert operation["responses"].keys() <= actual[key]["responses"].keys()


async def test_auth_health_and_resource_responses(api_client):
    health = await api_client.get("/api/v1/health")
    assert health.status_code == 200
    assert_response_schema(health, "/health", "get")
    token = await api_client.post(
        "/api/v1/auth/token", json={"username": "alice", "password": "alice-secret"}
    )
    assert token.status_code == 200
    assert_response_schema(token, "/auth/token", "post")

    resources = await api_client.get(
        "/api/v1/resources",
        headers={"Authorization": f"Bearer {token.json()['access_token']}"},
    )
    assert resources.status_code == 200
    assert_response_schema(resources, "/resources", "get")
    invalid = await api_client.post("/api/v1/auth/token", json={})
    assert invalid.status_code == 422
    assert_response_schema(invalid, "/auth/token", "post")
