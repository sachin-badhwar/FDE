# Module docstring describing the file and how to run the server or pytest suite.
"""
FastAPI Dependency Injection — All-in-One Student Program (Line-by-Line Explained)

Run locally:
    fastapi dev di_demo.py

Open Swagger UI:
    http://127.0.0.1:8000/docs

Run the built-in tests (using dependency_overrides):
    pytest di_demo.py
"""

# Import `Annotated` so we can attach FastAPI `Depends(...)` metadata to Python types.
from typing import Annotated

# Import FastAPI's routing, DI, header/query validation, error, request, and test tools.
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query, Request
# Import `TestClient` to send fake HTTP requests to `app` inside tests without starting a server.
from fastapi.testclient import TestClient


# ==============================================================================
# 1. REUSABLE FUNCTION DEPENDENCIES (with Annotated + Depends)
# ==============================================================================
# Define a reusable dependency function that extracts and validates pagination query params.
def pagination_params(
    # `skip` is an optional query parameter (`>= 0`) defaulting to `0`.
    skip: Annotated[int, Query(ge=0)] = 0,
    # `limit` is an optional query parameter (`1 <= limit <= 100`) defaulting to `10`.
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
# Return a dictionary containing the validated `skip` and `limit` values.
) -> dict[str, int]:
    # Build and return the pagination payload for route handlers.
    return {"skip": skip, "limit": limit}


# Create a reusable type alias so routes can write `page: PaginationDep` instead of repeating `Annotated[...]`.
PaginationDep = Annotated[dict[str, int], Depends(pagination_params)]


# ==============================================================================
# 2. CLEANUP DEPENDENCY USING `yield` (e.g., DB session / file handle)
# ==============================================================================
# Define a generator dependency for resources that need setup before and cleanup after a request.
def get_db_session():
    # Create a mock database session dictionary marked as open.
    session = {"open": True, "queries": []}
    # Log to stdout when the dependency starts (before the route runs).
    print("[DB] Session opened")
    # Enter `try` so cleanup is guaranteed even if an exception happens.
    try:
        # Yield `session` to FastAPI so it can be injected into routes/sub-dependencies.
        yield session
    # Run `finally` after the response finishes (or on error) to release resources.
    finally:
        # Mark the mock session as closed.
        session["open"] = False
        # Log to stdout confirming cleanup executed.
        print("[DB] Session closed (cleanup ran)")


# Type alias for injecting the database session via `Depends(get_db_session)`.
DBDep = Annotated[dict, Depends(get_db_session)]


# ==============================================================================
# 3. PER-REQUEST CACHING DEMO
# ==============================================================================
# Module-level counter to observe how often `get_request_id` actually executes across requests.
request_counter = 0


# Define a dependency that generates an incrementing integer ID per HTTP request.
def get_request_id() -> int:
    # Refer to the module-level `request_counter` variable instead of creating a local one.
    global request_counter
    # Increment the counter by 1 for a new (uncached) request evaluation.
    request_counter += 1
    # Return the new request ID.
    return request_counter


# Type alias for injecting the cached per-request ID.
RequestIdDep = Annotated[int, Depends(get_request_id)]


# ==============================================================================
# 4. CHAINED DEPENDENCIES (SUB-DEPENDENCIES)
# ==============================================================================
# Define an auth dependency that reads an HTTP header and optionally reuses the request's DB session.
def get_current_user(
    # Read the `X-Token` using HTTP request header; `None` if omitted.
    x_token: Annotated[str | None, Header()] = None,
    # Inject the DB dependency with a default `None` (note: in real DI, FastAPI resolves `DBDep`).
    db: DBDep = None,
# Return the authenticated user dictionary.
) -> dict:
    # Hardcoded demo token-to-user lookup table.
    users = {
        # Admin token mapping.
        "tok-admin": {"id": 1, "name": "Riya", "role": "admin"},
        # Student token mapping.
        "tok-student": {"id": 2, "name": "Aarav", "role": "student"},
    }
    # Look up the user by `x_token` (coercing `None` to `""` so `.get` never misses on `None`).
    # If fastAPI couldn't find the x_token from htttp request header, then it will give None to user and
    # raise exception below.
    user = users.get(x_token or "")
    # If no matching user was found, reject the request as unauthenticated.
    if not user:
        # Raise HTTP 401 Unauthorized with a clear error message.
        raise HTTPException(status_code=401, detail="Missing or invalid X-Token")

    # Guard against `None` in case someone calls the function directly in unit tests.
    if db is not None:
        # Record an audit query inside the shared per-request DB session.
        db["queries"].append(f"auth:{user['id']}")
    # Return the authenticated user record.
    return user


# Type alias for injecting the current user.
CurrentUserDep = Annotated[dict, Depends(get_current_user)]
print(CurrentUserDep)


# Define a sub-dependency that depends on `CurrentUserDep` and enforces the `admin` role.
def require_admin(user: CurrentUserDep) -> dict:
    """Sub-dependency that builds on `get_current_user` to enforce a role."""
    # Reject non-admin users with HTTP 403 Forbidden.
    if user["role"] != "admin":
        # Raise 403 because the user is authenticated, just not authorized.
        raise HTTPException(status_code=403, detail="Admin access required")
    # Pass the verified admin user forward to the route handler.
    return user


# Type alias for routes that require an admin user.
AdminUserDep = Annotated[dict, Depends(require_admin)]


# ==============================================================================
# 5. CALLABLE CLASS DEPENDENCY (Stateful configuration)
# ==============================================================================
# Define a configurable dependency class using `__init__` (config) and `__call__` (DI execution).
class RoleChecker:
    # Store configuration when instantiating `RoleChecker([...])`.
    def __init__(self, allowed_roles: list[str]) -> None:
        # Save the list of permitted roles on the instance.
        self.allowed_roles = allowed_roles

    # Make instances callable so FastAPI can treat `RoleChecker(...)` as a dependency.
    def __call__(self, user: CurrentUserDep) -> dict:
        # Check if the current user's role is in the allowed list.
        if user["role"] not in self.allowed_roles:
            # Raise HTTP 403 Forbidden if unauthorized.
            raise HTTPException(
                status_code=403,
                detail=f"Role '{user['role']}' not allowed. Need: {self.allowed_roles}",
            )
        # Return the authorized user dictionary.
        return user


# Type alias using a `RoleChecker` instance configured for staff and admins.
StaffOrAdminDep = Annotated[dict, Depends(RoleChecker(["staff", "admin"]))]


# ==============================================================================
# 6. GUARD-ONLY DEPENDENCY (No return value needed in the route)
# ==============================================================================
# Define an async dependency that logs each request and shares the cached `RequestIdDep`.
async def audit_log(request: Request, req_id: RequestIdDep) -> None:
    # Print the request ID, HTTP method, and URL path.
    print(f"[AUDIT] req_id={req_id} -> {request.method} {request.url.path}")


# ==============================================================================
# 7. ROUTER-LEVEL DEPENDENCIES
# ==============================================================================
# Create a modular router with a shared prefix, OpenAPI tag, and router-wide `audit_log` guard.
courses_router = APIRouter(
    # Prepend `/courses` to every route registered on this router.
    prefix="/courses",
    # Group all routes under "Courses" in Swagger UI (`/docs`).
    tags=["Courses"],
    # Run `audit_log` automatically before every endpoint in this router.
    dependencies=[Depends(audit_log)],
)


# Register `GET /courses/` on `courses_router`.
@courses_router.get("/")
# Define the async route handler and inject pagination, DB, request ID, and user dependencies.
async def list_courses(
    # Inject validated pagination dict.
    page: PaginationDep,
    # Inject the per-request DB session dict.
    db: DBDep,
    # Inject the per-request ID (same value `audit_log` saw for this request).
    req_id: RequestIdDep,
    # Inject the authenticated user dict.
    user: CurrentUserDep,
):
    # Append a simulated SQL query to the shared `db` session's query list.
    db["queries"].append("SELECT * FROM courses")
    # Return the JSON response combining dependency outputs and sliced course items.
    return {
        # Echo the cached request ID.
        "request_id": req_id,
        # Echo the authenticated user's name.
        "requested_by": user["name"],
        # Echo the validated pagination params.
        "pagination": page,
        # Show all queries recorded during this single request.
        "db_queries_in_request": db["queries"],
        # Slice the mock course list using `skip` and `limit`.
        "courses": ["FastAPI 101", "Databases with SQL"][page["skip"] : page["skip"] + page["limit"]],
    }


# Register `POST /courses/` on `courses_router`.
@courses_router.post("/")
# Require a `title` query parameter and enforce `StaffOrAdminDep` (discarding its return value with `_`).
async def create_course(title: str, _: StaffOrAdminDep):
    # Return confirmation JSON for the created course.
    return {"created": title}


# Register `DELETE /courses/{course_id}` with an additional route-level `audit_log` dependency.
@courses_router.delete(
    # Path parameter `course_id` identifying which course to delete.
    "/{course_id}",
    # Route-level guard example: runs in addition to the router-level dependency list.
    dependencies=[Depends(audit_log)],
)
# Inject the validated integer `course_id` and the `admin`-checked user.
async def delete_course(course_id: int, admin: AdminUserDep):
    # Return deletion confirmation including which admin performed it.
    return {"deleted_course_id": course_id, "deleted_by": admin["name"]}


# ==============================================================================
# 8. APP ASSEMBLY
# ==============================================================================
# Instantiate the main FastAPI application with a title shown in `/docs`.
app = FastAPI(title="FastAPI DI Trainer Demo")
# Mount `courses_router` onto `app` so its routes become active.
app.include_router(courses_router)


# ==============================================================================
# 9. TESTING WITH `dependency_overrides` (run with: pytest di_demo.py)
# ==============================================================================
# Define a pytest-compatible test function to verify DI overrides and authorization.
def test_list_courses_with_overridden_dependencies():
    # Create an in-memory fake DB dictionary to avoid real DB setup in tests.
    fake_db = {"open": True, "queries": ["test-seed"]}

    # Define a replacement generator for `get_db_session`.
    def override_get_db():
        # Yield the test's `fake_db` instance.
        yield fake_db

    # Define a replacement for `get_current_user` that returns a student without sending headers.
    def override_get_current_user():
        # Return a mock student user.
        return {"id": 99, "name": "Test Student", "role": "student"}

    # Swap out the real DB dependency inside FastAPI's override map.
    app.dependency_overrides[get_db_session] = override_get_db
    # Swap out the real auth dependency inside FastAPI's override map.
    app.dependency_overrides[get_current_user] = override_get_current_user

    # Use `try`/`finally` so dependency overrides are always cleaned up after the test.
    try:
        # Create a test client bound to `app`.
        client = TestClient(app)
        # Send a `GET` request with pagination query params.
        res = client.get("/courses/?skip=0&limit=1")
        # Verify the request succeeded with HTTP 200.
        assert res.status_code == 200
        # Parse the JSON response body.
        body = res.json()
        # Confirm the overridden user was injected into the route.
        assert body["requested_by"] == "Test Student"
        # Confirm pagination sliced the courses to 1 item.
        assert body["courses"] == ["FastAPI 101"]
        # Confirm the route wrote to `fake_db` (not a real database).
        assert "SELECT * FROM courses" in body["db_queries_in_request"]

        # Send a `DELETE` request as the overridden student user.
        del_res = client.delete("/courses/1")
        # Confirm `require_admin` blocks the student with HTTP 403 Forbidden.
        assert del_res.status_code == 403
    # Always execute cleanup regardless of whether assertions pass or fail.
    finally:
        # Clear all overrides so subsequent tests start with original dependencies.
        app.dependency_overrides.clear()