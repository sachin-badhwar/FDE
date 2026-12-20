from fastapi import FastAPI  # Import the FastAPI class to create the web application
from pydantic import BaseModel  # Import BaseModel to define and validate request body schemas

# Initialize the FastAPI application instance
app = FastAPI(title="Books API")


# Define a Pydantic model representing the expected JSON structure for a book
class Book(BaseModel):
    title: str  # Required string field for the book's title
    author: str  # Required string field for the author's name
    pages: int  # Required integer field for page count (type-checked/coerced by Pydantic)
    published_year: int | None = None  # Optional integer field; defaults to None if omitted


# In-memory list acting as a temporary store for created Book instances
books_db: list[Book] = []


# Register a POST endpoint at /books with a 201 Created default HTTP status code
@app.post("/books", status_code=201)
def create_book(book: Book):
    # FastAPI reads the JSON body, validates it against Book, and passes a Book instance
    books_db.append(book)  # Save the validated Book object into the in-memory list
    return {
        "message": "Book created successfully",  # Confirmation message in the response
        "book": book,  # Serialized Book data returned as JSON
        "total_books": len(books_db),  # Current count of books stored in memory
    }


# Register a GET endpoint at /books to retrieve all stored books
@app.get("/books")
def list_books():
    return {"books": books_db}  # Return the full list of books as JSON