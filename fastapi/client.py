import httpx

BASE_URL = "http://127.0.0.1:8000"


def add_book(title: str, author: str, pages: int, published_year: int | None = None) -> dict:
    payload = {
        "title": title,
        "author": author,
        "pages": pages,
        "published_year": published_year,
    }
    with httpx.Client(base_url=BASE_URL, timeout=5.0) as client:
        response = client.post("/books", json=payload)
        response.raise_for_status()
        return response.json()


if __name__ == "__main__":
    created = add_book("Atomic Habits", "James Clear", 320, 2018)
    print(created)