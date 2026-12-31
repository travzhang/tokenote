import pytest
from fastapi.testclient import TestClient

from tokenote.app import app


@pytest.fixture(scope="session")
def client():
    # 用 with 触发 lifespan，加载全部引擎；整个测试过程只加载一次
    with TestClient(app) as client:
        yield client


@pytest.fixture(scope="session")
def tokenize(client):
    def call(lang, *texts, **options):
        response = client.post(
            "/v1/tokenize", json={"lang": lang, "texts": texts, "options": options}
        )
        assert response.status_code == 200, response.text
        return [result["tokens"] for result in response.json()["results"]]

    return call
