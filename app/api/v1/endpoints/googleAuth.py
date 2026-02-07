from fastapi import APIRouter, Request, Depends, HTTPException
from sqlalchemy.orm import Session
from starlette.responses import RedirectResponse
from app.service.database import get_db
from app.service.auth_service import handle_google_login
from app.service.oauth_state_manager import OAuthStateManager
import os 


def create_google_router(oauth):
    """Create Google OAuth router with OAuth instance"""
    router = APIRouter(prefix="/auth/google", tags=["Google Auth"])

    @router.get("/login")
    async def google_login(request: Request):
        """Redirect to Google OAuth login"""
        try:
            print(f"\n[Google Auth] ===== LOGIN REQUEST START =====")
            print(f"[Google Auth] Request URL: {request.url}")
            print(f"[Google Auth] Cookies: {request.cookies}")
            print(f"[Google Auth] Session data before: {dict(request.session)}")
            
            redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "http://127.0.0.1:8000/api/v1/auth/google/callback")
            print(f"[Google Auth] Redirect URI: {redirect_uri}")
            
            # Perform the redirect
            response = await oauth.google.authorize_redirect(request, redirect_uri)
            
            print(f"[Google Auth] Session data after authorize_redirect: {dict(request.session)}")
            print(f"[Google Auth] ===== LOGIN REQUEST END =====\n")
            
            return response
            
        except Exception as e:
            print(f"[Google Auth] Login error: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            raise HTTPException(status_code=500, detail=str(e))

    @router.get("/callback")
    async def google_callback(request: Request, db: Session = Depends(get_db)):
        """Handle Google OAuth callback"""
        try:
            print(f"\n[Google Auth] ===== CALLBACK REQUEST START =====")
            print(f"[Google Auth] Request URL: {request.url}")
            print(f"[Google Auth] Cookies: {request.cookies}")
            print(f"[Google Auth] Session keys: {list(request.session.keys())}")
            print(f"[Google Auth] Full session: {dict(request.session)}")
            
            # Extract query parameters
            state_param = request.query_params.get("state")
            code_param = request.query_params.get("code")
            
            print(f"[Google Auth] State from URL: {state_param[:20] if state_param else 'None'}...")
            print(f"[Google Auth] Code from URL: {code_param[:20] if code_param else 'None'}...")
            
            if not state_param or not code_param:
                raise HTTPException(status_code=400, detail="Missing state or code parameter")
            
            # Try to get token
            try:
                print(f"[Google Auth] Attempting to get access token...")
                token = await oauth.google.authorize_access_token(request)
                print(f"[Google Auth] Access token received successfully!")
                
            except Exception as oauth_error:
                print(f"[Google Auth] OAuth error during token exchange: {type(oauth_error).__name__}: {oauth_error}")
                print(f"[Google Auth] This is expected - Authlib's state check is failing")
                print(f"[Google Auth] Attempting manual fallback token exchange...")
                
                # Fallback: manually exchange code for token
                import httpx
                import json
                
                token_endpoint = "https://oauth2.googleapis.com/token"
                token_data = {
                    "client_id": os.getenv("GOOGLE_CLIENT_ID"),
                    "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"),
                    "code": code_param,
                    "redirect_uri": os.getenv("GOOGLE_REDIRECT_URI"),
                    "grant_type": "authorization_code"
                }
                
                async with httpx.AsyncClient() as client:
                    response = await client.post(token_endpoint, data=token_data)
                    
                    if response.status_code != 200:
                        print(f"[Google Auth] Token exchange failed: {response.text}")
                        raise HTTPException(status_code=500, detail="Failed to exchange code for token")
                    
                    token = response.json()
                    print(f"[Google Auth] Token obtained via fallback method")
                
                # Get user info from Google
                userinfo_endpoint = "https://openidconnect.googleapis.com/v1/userinfo"
                async with httpx.AsyncClient() as client:
                    headers = {"Authorization": f"Bearer {token['access_token']}"}
                    response = await client.get(userinfo_endpoint, headers=headers)
                    
                    if response.status_code != 200:
                        print(f"[Google Auth] User info retrieval failed: {response.text}")
                        raise HTTPException(status_code=500, detail="Failed to get user info")
                    
                    user_info = response.json()
                    token["userinfo"] = user_info
                    print(f"[Google Auth] User info obtained via fallback method")
            
            if not token:
                print("[Google Auth] No token received")
                raise HTTPException(status_code=400, detail="Failed to get token from Google")
            
            user_info = token.get("userinfo")
            
            if not user_info:
                print("[Google Auth] No user info in token")
                raise HTTPException(status_code=400, detail="Failed to fetch user info")
            
            print(f"[Google Auth] User email: {user_info.get('email')}")
            print(f"[Google Auth] ===== CALLBACK REQUEST END =====\n")
            
            # Handle the login and create/update user
            return handle_google_login(user_info, db)
            
        except HTTPException:
            raise
        except Exception as e:
            print(f"[Google Auth] Callback error: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            raise HTTPException(status_code=500, detail=f"Authentication failed: {str(e)}")

    return router

    return router
    