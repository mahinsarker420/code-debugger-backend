#!/usr/bin/env python3
"""
OAuth Configuration Validator
Checks if your Google OAuth redirect URI is properly configured
"""

import os
from dotenv import load_dotenv

load_dotenv()

print("=" * 60)
print("GOOGLE OAUTH CONFIGURATION VALIDATOR")
print("=" * 60)

google_client_id = os.getenv("GOOGLE_CLIENT_ID")
google_client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "http://127.0.0.1:8000/api/v1/auth/google/callback")

print(f"\n✓ GOOGLE_CLIENT_ID: {google_client_id[:20] if google_client_id else 'NOT SET'}...")
print(f"✓ GOOGLE_CLIENT_SECRET: {'SET' if google_client_secret else 'NOT SET'}")
print(f"✓ GOOGLE_REDIRECT_URI: {redirect_uri}")

print("\n" + "=" * 60)
print("INSTRUCTIONS:")
print("=" * 60)
print("""
1. Go to: https://console.cloud.google.com/
2. Select your Google Cloud Project
3. Navigate to: Credentials (left sidebar)
4. Click on your OAuth 2.0 Client ID
5. Under "Authorized redirect URIs", add or update:
   
   """ + redirect_uri + """
   
6. Click SAVE
7. Restart your backend server

The redirect URI MUST match EXACTLY with:
  ✓ Protocol: http://
  ✓ Host: 127.0.0.1
  ✓ Port: 8000
  ✓ Path: /api/v1/auth/google/callback
""")

print("\n" + "=" * 60)
print("TESTING ENDPOINTS:")
print("=" * 60)
print(f"Login endpoint:    http://127.0.0.1:8000/api/v1/auth/google/login")
print(f"Callback endpoint: {redirect_uri}")
print("=" * 60)
