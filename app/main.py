from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from authlib.integrations.starlette_client import OAuth
from app.routes.user_routes import router as user_router
from app.routes.sandbox_routes import router as sandbox_router
from app.routes.debugger_routes import router as debugger_router
from app.api.v1.endpoints.googleAuth import create_google_router
from app.service.database import Base, engine
from app import models
import os,json
from dotenv import load_dotenv

load_dotenv()

# Validate required environment variables
REQUIRED_ENV_VARS = ["SESSION_SECRET_KEY", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "CORS_ALLOWED_ORIGINS"]
for var in REQUIRED_ENV_VARS:
    if not os.getenv(var):
        print(f"WARNING: {var} is not set in environment variables")

Base.metadata.create_all(bind=engine)
SECRET_KEY = os.getenv("SESSION_SECRET_KEY", "dev-secret-key-change-in-production")
REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "http://127.0.0.1:8000/api/v1/auth/google/callback")

# Parse CORS origins from environment
try:
    origin = json.loads(os.getenv("CORS_ALLOWED_ORIGINS", '["http://localhost:3000"]'))
except Exception as e:
    print(f"Error parsing CORS origins: {e}")
    origin = ["http://localhost:3000"]

print(f"[Backend] Starting with CORS origins: {origin}")
print(f"[Backend] Google OAuth Redirect URI: {REDIRECT_URI}")
print(f"[Backend] Google OAuth Client ID: {os.getenv('GOOGLE_CLIENT_ID', 'NOT SET')[:20]}...")

app = FastAPI()

# CRITICAL: Add SessionMiddleware FIRST with proper configuration
# For localhost development, use "lax" instead of "none"
# "none" requires HTTPS which localhost doesn't have
app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    same_site="lax",  # Use "lax" for localhost (not "none")
    https_only=False,  # localhost doesn't use HTTPS
    max_age=86400,  # 24 hours
    session_cookie="session",
    path="/",  # Ensure cookie is available for all paths
)

# Add CORS middleware with proper credentials support
app.add_middleware(
    CORSMiddleware,
    allow_origins=origin,
    allow_credentials=True,  # CRITICAL: Allow credentials for session cookies
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Initialize OAuth with proper configuration
oauth = OAuth()
oauth.register(
    name='google',
    client_id=os.getenv("GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={
        'scope': 'openid email profile'
    },
)

print("[Backend] OAuth configured successfully")

app.include_router(user_router, prefix="/api/user")
app.include_router(sandbox_router, prefix="/api/sandbox")
app.include_router(debugger_router, prefix="/api/debugger")
app.include_router(create_google_router(oauth), prefix="/api/v1")


@app.get("/")
def read_root():
    return {"message": "Welcome to the Debugger Backend API", "status": "online"}

@app.get("/health")
def health_check():
    return {"status": "healthy", "backend": "online"}
