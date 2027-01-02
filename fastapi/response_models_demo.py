# Standard library: gives us an Enum for fixed status values (e.g., book availability)
from enum import Enum
# Standard library: lets us attach Pydantic/FastAPI metadata to Python type hints
from typing import Annotated

# FastAPI imports:s
# - FastAPI: creates the web application
# - HTTPException: raises HTTP errors like 404 Not Found
# - Response: lets us return headers/empty bodies (e.g., 204 No Content)
# - status: readable HTTP status code constants
from fastapi import FastAPI, HTTPException, Response, status
# Pydantic imports:
# - BaseModel: schema/model base class
# - ConfigDict: controls model-level behavior
# - Field: adds defaults/validation/metadata
from pydantic import BaseModel, ConfigDict, Field

# Creates a standalone FastAPI app for learning response_model
app = FastAPI(title="Books API - response_model Deep Dive")


# =====================================================================
# 1. DOMAIN ENUM & INTERNAL MODEL (never returned directly)
# =====================================================================


class BookStatus(str, Enum):
    # Allowed values for book availability
    AVAILABLE = "available"
    CHECKED_OUT = "checked_out"


class BookRecord(BaseModel):
    """Represents what lives in memory/database (includes secret/internal fields)."""

    # Unique book ID
    id: int
    # Book title
    title: str
    # Author name
    author: str
    # Page count
    pages: int
    # Availability status
    status: BookStatus = BookStatus.AVAILABLE
    # Internal/private fields that clients should NEVER see
    supplier_cost: float
    warehouse_bin: str
    internal_notes: str = ""


# =====================================================================
# 2. DIFFERENT RESPONSE MODELS FOR DIFFERENT ENDPOINTS
# =====================================================================


class BookPublic(BaseModel):
    """Default public contract: hides supplier_cost, warehouse_bin, internal_notes."""

    # Allows Pydantic to read attributes off objects (like BookRecord or ORM rows)
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    author: str
    pages: int
    status: BookStatus


class BookSummary(BaseModel):
    """Lightweight contract for list views (fewer fields than BookPublic)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    author: str


class BookStaffView(BookPublic):
    """Role-specific contract: includes staff metadata, still no raw DB dump."""

    warehouse_bin: str
    internal_notes: str


class BookCreateInput(BaseModel):
    """Request body schema for creating a book."""

    title: Annotated[str, Field(min_length=1, max_length=150)]
    author: Annotated[str, Field(min_length=1, max_length=100)]
    pages: Annotated[int, Field(gt=0, le=10000)]
    supplier_cost: Annotated[float, Field(gt=0)]
    warehouse_bin: Annotated[str, Field(min_length=1, max_length=30)]


class BookCreatedResponse(BaseModel):
    """Envelope response for POST /books."""

    message: str
    book: BookPublic


# =====================================================================
# 3. IN-MEMORY SEED DATA (for this standalone demo)
# =====================================================================

# Seeded records so you can test GET endpoints immediately
BOOKS_DB: list[BookRecord] = [
    BookRecord(
        id=1,
        title="Atomic Habits",
        author="James Clear",
        pages=320,
        status=BookStatus.AVAILABLE,
        supplier_cost=9.50,
        warehouse_bin="A-12",
        internal_notes="Restock before Q3",
    ),
    BookRecord(
        id=2,
        title="Designing Data-Intensive Applications",
        author="Martin Kleppmann",
        pages=616,
        status=BookStatus.CHECKED_OUT,
        supplier_cost=34.00,
        warehouse_bin="C-04",
        internal_notes="High demand",
    ),
]


def _get_record(book_id: int) -> BookRecord:
    """Finds a BookRecord by ID or raises 404."""
    # Scan stored records for a matching ID
    for record in BOOKS_DB:
        if record.id == book_id:
            return record
    # Raise 404 if not found
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")


# =====================================================================
# 4. ROUTES DEMONSTRATING response_model BEHAVIORS
# =====================================================================


@app.post(
    "/books",
    # HTTP 201 for newly created resource
    status_code=status.HTTP_201_CREATED,
    # Enforces BookCreatedResponse shape in Swagger UI and runtime serialization
    response_model=BookCreatedResponse,
)
def create_book(payload: BookCreateInput) -> BookRecord:
    # Compute next ID safely even if records were deleted
    next_id = max((b.id for b in BOOKS_DB), default=0) + 1
    # Build internal BookRecord (includes supplier_cost & warehouse_bin)
    record = BookRecord(id=next_id, **payload.model_dump())
    # Save to in-memory list
    BOOKS_DB.append(record)
    # Notice we return a dict containing a BookRecord; FastAPI uses response_model
    # to coerce `book` into BookPublic (stripping supplier_cost & warehouse_bin)
    return {"message": "Book created", "book": record}


@app.get(
    "/books",
    # Returns a list of lightweight BookSummary objects (not full BookRecord)
    response_model=list[BookSummary],
)
def list_books() -> list[BookRecord]:
    # Returning BookRecord list is safe here because response_model=list[BookSummary]
    # filters every item down to id, title, and author
    return BOOKS_DB


@app.get(
    "/books/{book_id}",
    # Standard public contract
    response_model=BookPublic,
)
def get_book(book_id: int) -> BookRecord:
    # Returns BookRecord; FastAPI strips supplier_cost, warehouse_bin, internal_notes
    return _get_record(book_id)


@app.get(
    "/books/{book_id}/staff",
    # Staff-specific contract (includes warehouse_bin & internal_notes, still hides supplier_cost)
    response_model=BookStaffView,
)
def get_book_for_staff(book_id: int) -> BookRecord:
    # Same underlying record, different response_model contract
    return _get_record(book_id)


@app.get(
    "/books/{book_id}/exclude-defaults",
    # Public contract, plus FastAPI options to trim response payloads
    response_model=BookPublic,
    # Omits fields equal to their default values (e.g., if status stayed default in a schema)
    response_model_exclude_defaults=True,
)
def get_book_trimmed(book_id: int) -> BookRecord:
    # Returns the record; check /docs to compare with GET /books/{book_id}
    return _get_record(book_id)


@app.delete(
    "/books/{book_id}",
    # 204 responses must have no body
    status_code=status.HTTP_204_NO_CONTENT,
    # Explicitly marks that no response body model is returned
    response_model=None,
)
def delete_book(book_id: int) -> Response:
    # Find record (or 404)
    record = _get_record(book_id)
    # Remove from list
    BOOKS_DB.remove(record)
    # Return empty 204 response
    return Response(status_code=status.HTTP_204_NO_CONTENT)