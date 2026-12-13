from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi import _rate_limit_exceeded_handler

from app.database import init_db
from app.middleware import RequestMiddleware
from app.middleware.rate_limiter import limiter
from app.routes.accounts import router as accounts_router
from app.routes.properties import router as properties_router

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

init_db()

app = FastAPI(
    title="Lahore Property Finder",
    description="Search active properties for sale in Lahore using Zameen listings.",
    version="1.2.0",
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(RequestMiddleware)
app.add_middleware(SlowAPIMiddleware)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.include_router(accounts_router, prefix="/api/v1", tags=["Accounts"])
app.include_router(properties_router, prefix="/api/v1", tags=["Properties"])


@app.get("/property", include_in_schema=False)
def property_page():
    return FileResponse(STATIC_DIR / "property.html")


@app.get("/login", include_in_schema=False)
def login_page():
    return FileResponse(STATIC_DIR / "login.html")


@app.get("/register", include_in_schema=False)
def register_page():
    return FileResponse(STATIC_DIR / "register.html")


@app.get("/plans", include_in_schema=False)
def plans_page():
    return FileResponse(STATIC_DIR / "plans.html")


@app.get("/dashboard", include_in_schema=False)
def dashboard_page():
    return FileResponse(STATIC_DIR / "dashboard.html")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR / "index.html")
