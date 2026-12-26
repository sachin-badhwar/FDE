from fastapi import FastAPI, HTTPException, Response  # FastAPI app, HTTP error helper, and raw Response object  # Import the FastAPI class to create the web application
from pydantic import BaseModel  # Import BaseModel to define and validate request body schemas

# Initialize the FastAPI application instance , this script is for request model and test it using complete_httpx_client.
app = FastAPI(title="Books API")


# Define a Pydantic model representing the expected JSON structure for a book
class BookCreate(BaseModel):
    title: str  # Required string field for the book's title
    author: str  # Required string field for the author's name
    pages: int  # Required integer field for page count (type-checked/coerced by Pydantic)
    published_year: int | None = None  # Optional integer field; defaults to None if omitted


# Schema for a stored book (inherits all fields from BookCreate and adds 'id')
class Book(BookCreate):
    id: int  # Unique integer identifier assigned by the server

# Schema for partial updates (PATCH): every field is optional so clients only send what changed
class BookPatch(BaseModel):
    title: str | None = None  # Optional new title
    author: str | None = None  # Optional new author
    pages: int | None = None  # Optional new page count
    published_year: int | None = None  # Optional new publication year


# In-memory list acting as a temporary store for created Book instances
books_db: list[Book] = [] # In-memory list acting as a temporary database (resets on restart)
next_id = 1  # Simple auto-incrementing counter for assigning unique book IDs

# Register a POST endpoint at /books with a 201 Created default HTTP status code
@app.post("/books", status_code=201)
def create_book(book: BookCreate):
    # FastAPI reads the JSON body, validates it against Book, and passes a Book instance
    global next_id # Allow modifying the module-level next_id counter inside this function
    stored = Book(id=next_id, **book.model_dump())  # Combine the new ID with the validated request fields
    next_id += 1  # Increment the counter so the next book gets a unique ID
    books_db.append(stored)  # Save the Book object in the in-memory list
    return {
        "message": "Book created successfully",  # Confirmation message in the response
        "book": stored,  # Newly created book (including its assigned id)
        "total_books": len(books_db),  # Current count of books stored in memory
    }


# GET /books — Retrieve all books, with optional query parameters (?limit=10&author=...)
@app.get("/books")
def list_books(limit: int | None = None, author: str | None = None):
    results = books_db  # Start with all stored books
    if author is not None:  # If the client passed ?author=...
        results = [b for b in results if b.author.lower() == author.lower()]  # Case-insensitive filter by author
    if limit is not None:  # If the client passed ?limit=...
        results = results[:limit]  # Slice the list to return at most 'limit' books
    return {"books": results}  # Return the filtered list as JSON


# HEAD /books — Return headers and status without a response body
@app.head("/books")
def head_books():
    return Response(
        status_code=200,  # Standard OK status
        headers={"X-Total-Books": str(len(books_db))},  # Custom header reporting book count
    )


# OPTIONS /books — Inform clients which HTTP methods are allowed on /books
@app.options("/books")
def options_books():
    return Response(
        status_code=204,  # No Content (no response body needed)
        headers={"Allow": "GET, POST, HEAD, OPTIONS"},  # Advertised supported methods for this route
    )


# GET /books/{book_id} — Retrieve a single book by its ID path parameter
@app.get("/books/{book_id}")
def get_book(book_id: int):
    for book in books_db:  # Scan through all stored books
        if book.id == book_id:  # Check if the ID matches
            return book  # Return the matching Book as JSON (200 OK)
    raise HTTPException(status_code=404, detail="Book not found")  # Return 404 if no match exists


# PUT /books/{book_id} — Fully replace an existing book with a new BookCreate payload
@app.put("/books/{book_id}")
def replace_book(book_id: int, payload: BookCreate):
    for idx, book in enumerate(books_db):  # Loop with index so we can overwrite the list item in place
        if book.id == book_id:  # Found the target book
            updated = Book(id=book_id, **payload.model_dump())  # Build replacement Book keeping the same ID
            books_db[idx] = updated  # Replace the old book in the list
            return updated  # Return the updated Book as JSON (200 OK)
    raise HTTPException(status_code=404, detail="Book not found")  # Return 404 if ID doesn't exist


# PATCH /books/{book_id} — Partially update only the fields provided in the request body
@app.patch("/books/{book_id}")
def update_book(book_id: int, payload: BookPatch):
    for idx, book in enumerate(books_db):  # Loop with index to update the matching item
        if book.id == book_id:  # Found the target book
            updates = payload.model_dump(exclude_unset=True)  # Extract ONLY fields the client actually sent
            updated = book.model_copy(update=updates)  # Create a copy of the existing book with those fields merged in
            books_db[idx] = updated  # Save the updated book back into the list
            return updated  # Return the updated Book as JSON (200 OK)
    raise HTTPException(status_code=404, detail="Book not found")  # Return 404 if ID doesn't exist


# DELETE /books/{book_id} — Remove a book by its ID
@app.delete("/books/{book_id}")
def delete_book(book_id: int):
    for idx, book in enumerate(books_db):  # Loop with index so we can pop the item
        if book.id == book_id:  # Found the target book
            deleted = books_db.pop(idx)  # Remove it from the list and keep a reference to return
            return {"message": "Book deleted", "book": deleted}  # Return confirmation and the deleted book
    raise HTTPException(status_code=404, detail="Book not found")  # Return 404 if ID doesn't exist


"""
# Register a GET endpoint at /books to retrieve all stored books
@app.get("/books")
def list_books():
    return {"books": books_db}  # Return the full list of books as JSON

    """