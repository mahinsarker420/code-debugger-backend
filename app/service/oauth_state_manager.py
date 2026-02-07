"""
OAuth State Manager
Manages OAuth state tokens with proper session handling and debugging
"""

import os
import json
from datetime import datetime, timedelta
from typing import Optional, Dict

# In-memory state storage (for development)
# In production, use Redis or database
_STATE_STORAGE: Dict[str, Dict] = {}


class OAuthStateManager:
    """Manages OAuth state tokens for CSRF protection"""
    
    @staticmethod
    def save_state(state: str, request=None, provider: str = "google") -> None:
        """Save OAuth state token"""
        try:
            if request and hasattr(request, 'session'):
                # Store in session (preferred method)
                session_key = f"oauth_state_{provider}"
                request.session[session_key] = state
                print(f"[OAuthState] State saved to session: {state[:20]}...")
            else:
                # Fallback to in-memory storage
                _STATE_STORAGE[state] = {
                    "provider": provider,
                    "created_at": datetime.utcnow().isoformat(),
                    "expires_at": (datetime.utcnow() + timedelta(minutes=10)).isoformat()
                }
                print(f"[OAuthState] State saved to memory: {state[:20]}...")
        except Exception as e:
            print(f"[OAuthState] Error saving state: {e}")
            # Still store in memory as fallback
            _STATE_STORAGE[state] = {
                "provider": provider,
                "created_at": datetime.utcnow().isoformat(),
                "expires_at": (datetime.utcnow() + timedelta(minutes=10)).isoformat()
            }

    @staticmethod
    def get_state(request, provider: str = "google") -> Optional[str]:
        """Retrieve OAuth state token from session"""
        try:
            if request and hasattr(request, 'session'):
                session_key = f"oauth_state_{provider}"
                state = request.session.get(session_key)
                if state:
                    print(f"[OAuthState] State retrieved from session: {state[:20]}...")
                    return state
                else:
                    print(f"[OAuthState] No state found in session for key: {session_key}")
                    print(f"[OAuthState] Session keys: {list(request.session.keys())}")
            
            return None
        except Exception as e:
            print(f"[OAuthState] Error retrieving state from session: {e}")
            return None

    @staticmethod
    def verify_state(received_state: str, request=None, provider: str = "google") -> bool:
        """Verify OAuth state token matches what we stored"""
        try:
            stored_state = OAuthStateManager.get_state(request, provider)
            
            if stored_state:
                if stored_state == received_state:
                    print(f"[OAuthState] State verification SUCCESS")
                    # Clean up after verification
                    if request and hasattr(request, 'session'):
                        session_key = f"oauth_state_{provider}"
                        del request.session[session_key]
                    return True
                else:
                    print(f"[OAuthState] State mismatch!")
                    print(f"[OAuthState] Stored: {stored_state[:20] if stored_state else 'None'}...")
                    print(f"[OAuthState] Received: {received_state[:20] if received_state else 'None'}...")
                    return False
            
            # Check in-memory storage
            if received_state in _STATE_STORAGE:
                state_data = _STATE_STORAGE[received_state]
                expires_at = datetime.fromisoformat(state_data["expires_at"])
                if datetime.utcnow() < expires_at:
                    print(f"[OAuthState] State verified from memory storage")
                    del _STATE_STORAGE[received_state]
                    return True
                else:
                    print(f"[OAuthState] State expired in memory storage")
                    return False
            
            print(f"[OAuthState] State not found in any storage")
            return False
            
        except Exception as e:
            print(f"[OAuthState] Error verifying state: {e}")
            return False

    @staticmethod
    def cleanup_expired_states() -> None:
        """Remove expired states from in-memory storage"""
        now = datetime.utcnow()
        expired_states = [
            state for state, data in _STATE_STORAGE.items()
            if datetime.fromisoformat(data["expires_at"]) < now
        ]
        for state in expired_states:
            del _STATE_STORAGE[state]
        if expired_states:
            print(f"[OAuthState] Cleaned up {len(expired_states)} expired states")
