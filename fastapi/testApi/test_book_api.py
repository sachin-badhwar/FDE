from fastapi.testclient import TestClient
import pytest

from main import app, books_db

client = TestClient(app)

@pytest.fixture(autouse=True)
def clear_db():
    books_db.clear()
    yield
    books_db.clear()


def test_create_and_list_books():
    payload = {
        "title": "Dune",
        "author": "Frank Herbert",
        "pages": 688,
        "published_year": 1965,
    }

    create_res = client.post("/books", json=payload)
    assert create_res.status_code == 201
    body = create_res.json()
    assert body["total_books"] == 1
    assert body["book"]["title"] == "Dune"

    list_res = client.get("/books")
    assert list_res.status_code == 200
    assert len(list_res.json()["books"]) == 1


def test_create_book_invalid_pages_returns_422():
    res = client.post(
        "/books",
        json={"title": "Bad Book", "author": "Anon", "pages": "not-an-int"},
    )
    assert res.status_code == 422