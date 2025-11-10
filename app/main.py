import os
import json
import secrets
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import redis.asyncio as redis
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from app.routes import router as app_router

# Load environment variables
load_dotenv(dotenv_path="config/.env")
SESSION_SECRET_KEY = os.getenv('SESSION_SECRET_KEY', 'your-fallback-secret')

# Create Redis client at module level
redis_client = redis.from_url("redis://localhost", encoding="utf8", decode_responses=True)

# Define the middleware BEFORE app startup
class RedisSessionMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, redis_client: redis.Redis, secret_key: str):
        super().__init__(app)
        self.redis = redis_client
        self.secret_key = secret_key

    async def dispatch(self, request: Request, call_next):
        session_id = request.cookies.get("session_id")
        if session_id:
            data = await self.redis.get(f"session:{session_id}")
            if data:
                request.state.session = json.loads(data)
            else:
                request.state.session = {}
        else:
            request.state.session = {}

        response = await call_next(request)

        if hasattr(request.state, "session"):
            if not session_id:
                session_id = secrets.token_urlsafe(32)
                response.set_cookie("session_id", session_id, httponly=True, samesite="lax")
            await self.redis.set(f"session:{session_id}", json.dumps(request.state.session), ex=60*60*24*7)  # 7 days

        return response

# Create FastAPI app
app = FastAPI()
templates = Jinja2Templates(directory="app/templates")

# Add middlewares (all at the top, before running the app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000"],  # Adjust this in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RedisSessionMiddleware, redis_client=redis_client, secret_key=SESSION_SECRET_KEY)

# Mount static files
app.mount("/static", StaticFiles(directory="app/static"), name="static")

# Include routers
app.include_router(app_router)

@app.get("/")
async def read_root(request: Request):
    return templates.TemplateResponse("home.html", {"request": request})

# (Optional) shutdown event to close redis cleanly
@app.on_event("shutdown")
async def shutdown_event():
    await redis_client.close()
