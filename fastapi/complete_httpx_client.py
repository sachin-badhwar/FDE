import asyncio  # Standard library module used to run async functions (like AsyncClient) concurrently
import httpx  # Modern HTTP client library supporting both sync and async requests

BASE_URL = "http://127.0.0.1:8000"  # Root address where your FastAPI server is running


def make_client(timeout: float = 5.0) -> httpx.Client:
    """Create a reusable synchronous HTTP client with default headers."""
    return httpx.Client(  # Initializes a session that reuses TCP connections (faster than one-off httpx.get/post calls)
        base_url=BASE_URL,  # Prepends this URL to every relative path like "/books"
        timeout=timeout,  # Fails with TimeoutException if a request takes longer than 5.0 seconds
        headers={  # Default HTTP headers attached to every request sent by this client
            "Accept": "application/json",  # Tells the server we expect JSON responses
            "X-Client-Name": "books-client",  # Custom header identifying this client (useful for server logs)
        },
    )


def print_response(label: str, response: httpx.Response) -> None:
    print(f"\n--- {label} ---")  # Prints a readable section header in the terminal
    print(f"Status: {response.status_code} {response.reason_phrase}")  # Prints HTTP status code (e.g., 200 OK, 201 Created)
    if response.content:  # Checks if the response body is non-empty (HEAD/204 responses have empty bodies)
        content_type = response.headers.get("content-type", "")  # Safely reads the Content-Type header
        if "application/json" in content_type:  # Checks whether the server returned JSON
            print("JSON:", response.json())  # Parses the JSON body into a Python dict/list and prints it
        else:
            print("Text:", response.text)  # Falls back to printing the raw decoded text (e.g., HTML or plain text)


def list_books(client: httpx.Client, limit: int | None = None, author: str | None = None) -> httpx.Response:
    """GET: Retrieve books, optionally passing query parameters."""
    params: dict[str, int | str] = {}  # Dictionary that will become URL query parameters (e.g., ?limit=10&author=Clear)
    if limit is not None:  # Only include 'limit' if the caller provided it
        params["limit"] = limit  # Adds limit to query params
    if author is not None:  # Only include 'author' if the caller provided it
        params["author"] = author  # Adds author to query params
    return client.get("/books", params=params)  # Sends GET http://127.0.0.1:8000/books?...


def get_book(client: httpx.Client, book_id: int) -> httpx.Response:
    """GET: Retrieve a single resource by path parameter."""
    return client.get(f"/books/{book_id}")  # Embeds book_id into the URL path and sends a GET request


def create_book(
    client: httpx.Client,  # Reusable httpx.Client instance passed in by the caller
    title: str,  # Required book title matching the FastAPI Book schema
    author: str,  # Required book author matching the FastAPI Book schema
    pages: int,  # Required integer page count
    published_year: int | None = None,  # Optional year; defaults to None (serialized as JSON null)
) -> httpx.Response:
    """POST: Create a new book with a JSON request body."""
    payload = {  # Builds a Python dictionary matching the expected Book JSON structure
        "title": title,  # Sets JSON field "title"
        "author": author,  # Sets JSON field "author"
        "pages": pages,  # Sets JSON field "pages"
        "published_year": published_year,  # Sets JSON field "published_year"
    }
    return client.post("/books", json=payload)  # Serializes payload to JSON, sets Content-Type: application/json, and sends POST


def replace_book(client: httpx.Client, book_id: int, payload: dict) -> httpx.Response:
    """PUT: Replace an entire book resource."""
    return client.put(f"/books/{book_id}", json=payload)  # Sends PUT with the full replacement object as JSON


def update_book(client: httpx.Client, book_id: int, partial_payload: dict) -> httpx.Response:
    """PATCH: Partially update fields on a book resource."""
    return client.patch(f"/books/{book_id}", json=partial_payload)  # Sends PATCH with only the fields to update


def delete_book(client: httpx.Client, book_id: int) -> httpx.Response:
    """DELETE: Remove a book resource."""
    return client.delete(f"/books/{book_id}")  # Sends HTTP DELETE for the specified book_id


def head_books(client: httpx.Client) -> httpx.Response:
    """HEAD: Fetch headers/status without downloading a response body."""
    return client.head("/books")  # Same as GET, except the server omits the response body


def options_books(client: httpx.Client) -> httpx.Response:
    """OPTIONS: Inspect allowed HTTP methods/CORS info for a route."""
    return client.options("/books")  # Asks the server which HTTP methods are supported on /books


def run_sync_demo() -> None:
    try:  # Wraps network calls so connection/timeout/HTTP errors are handled cleanly
        with make_client() as client:  # Context manager: opens the client and guarantees it closes when done
            # 1. POST (create)
            created_res = create_book(client, "meri book ed2", "Sachin B", 320, 2018)  # Sends POST /books
            print_response("POST /books", created_res)  # Logs status and JSON returned by FastAPI
            created_res.raise_for_status()  # Raises httpx.HTTPStatusError if status is 4xx or 5xx

            book_id = created_res.json()["book"]["id"]

            # 2. GET (list + query params)
            list_res = list_books(client, limit=10)  # Sends GET /books?limit=10
            print_response("GET /books", list_res)  # Logs status and list of books
            list_res.raise_for_status()  # Ensures we stop if the GET failed

            # 3. HEAD & OPTIONS (metadata probes)
            print_response("HEAD /books", head_books(client))  # Checks /books headers with no body
            print_response("OPTIONS /books", options_books(client))  # Checks allowed methods on /books

            # 4. GET by ID, PUT, PATCH, DELETE (requires those routes in main.py)
            for label, res in [  # Loops through pairs of (display label, httpx.Response)
                (f"GET /books/{book_id}", get_book(client, book_id)),  # Tries fetching book with ID 1
                (
                    f"PUT /books/{book_id}",  # Label for the full replacement request
                    replace_book(  # Calls PUT /books/1
                        client,  # Active client session
                        book_id,  # Target book ID
                        {  # Full replacement book payload
                            "title": "Atomic Habits (2nd Ed)",
                            "author": "James Clear",
                            "pages": 336,
                            "published_year": 2018,
                        },
                    ),
                ),
                (f"PATCH /books/{book_id}", update_book(client, book_id, {"pages": 340})),  # Updates only the 'pages' field
                (f"DELETE /books/{book_id}", delete_book(client, book_id)),  # Deletes book with book_id 
            ]:
                print_response(label, res)  # Prints each response (expect 404/405 until those routes exist in main.py)

    except httpx.ConnectError:  # Raised when nothing is listening on 127.0.0.1:8000
        print("Could not connect to server. Start FastAPI first: fastapi dev main.py")  # Friendly hint to start the server
    except httpx.TimeoutException:  # Raised when a request exceeds timeout=5.0 seconds
        print("Request timed out.")  # Reports timeout failure
    except httpx.HTTPStatusError as exc:  # Raised by .raise_for_status() on 4xx/5xx responses
        print(f"HTTP error {exc.response.status_code}: {exc.response.text}")  # Prints the exact error status and server message


async def run_async_demo() -> None:
    """AsyncClient equivalent for concurrent requests or async apps."""
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=5.0) as client:  # Async context manager for non-blocking HTTP calls
        responses = await asyncio.gather(  # Fires multiple HTTP requests concurrently and waits for all to finish
            client.get("/books"),  # First concurrent request: GET /books
            client.post(  # Second concurrent request: POST /books
                "/books",
                json={"title": "Deep Work", "author": "Cal Newport", "pages": 296},  # JSON body for the new book
            ),
            return_exceptions=True,  # Returns exceptions as list items instead of aborting the other requests
        )
        for res in responses:  # Iterates over each result returned by asyncio.gather
            if isinstance(res, Exception):  # Checks if that specific request raised an exception
                print("Async error:", res)  # Prints the exception without crashing the loop
            else:
                print_response(f"ASYNC {res.request.method} {res.request.url.path}", res)  # Prints method, path, and response


if __name__ == "__main__":  # Runs only when executed directly (e.g., python complete_httpx_client.py), not when imported
    run_sync_demo()  # Runs the synchronous httpx walkthrough
    # Uncomment to also test AsyncClient:
    # asyncio.run(run_async_demo())  # Starts an event loop to run the async coroutine