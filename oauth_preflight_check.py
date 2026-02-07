#!/usr/bin/env python3
"""
Google OAuth Pre-Flight Checklist
Verify everything is configured correctly before testing
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment
load_dotenv()

print("=" * 70)
print("GOOGLE OAUTH PRE-FLIGHT CHECKLIST")
print("=" * 70)

checks = []

# Check 1: Environment Variables
print("\n1. ENVIRONMENT VARIABLES")
print("-" * 70)

required_vars = {
    "GOOGLE_CLIENT_ID": "Google OAuth Client ID",
    "GOOGLE_CLIENT_SECRET": "Google OAuth Secret",
    "SESSION_SECRET_KEY": "Session Secret Key",
    "GOOGLE_REDIRECT_URI": "Google Redirect URI",
    "CORS_ALLOWED_ORIGINS": "CORS Allowed Origins"
}

all_env_ok = True
for var, description in required_vars.items():
    value = os.getenv(var)
    if value:
        # Show masked value for security
        if var in ["GOOGLE_CLIENT_SECRET", "SESSION_SECRET_KEY"]:
            display_value = f"SET (length: {len(value)})"
        else:
            display_value = str(value)[:50] + ("..." if len(str(value)) > 50 else "")
        
        print(f"✓ {var}: {display_value}")
        checks.append(True)
    else:
        print(f"✗ {var}: NOT SET")
        checks.append(False)
        all_env_ok = False

if not all_env_ok:
    print("\n⚠️  MISSING ENVIRONMENT VARIABLES!")
    print("Create/update your .env file in debugger-backend/")
    sys.exit(1)

# Check 2: Redirect URI Format
print("\n2. REDIRECT URI VALIDATION")
print("-" * 70)

redirect_uri = os.getenv("GOOGLE_REDIRECT_URI")
expected_parts = {
    "protocol": "http://",
    "host": "127.0.0.1",
    "port": "8000",
    "path": "/api/v1/auth/google/callback"
}

redirect_ok = True
if redirect_uri.startswith("http://127.0.0.1:8000/api/v1/auth/google/callback"):
    print(f"✓ Redirect URI: {redirect_uri}")
    print("✓ Format is correct for localhost development")
    checks.append(True)
else:
    print(f"✗ Redirect URI: {redirect_uri}")
    print("✗ Expected: http://127.0.0.1:8000/api/v1/auth/google/callback")
    print("\n  Required parts:")
    for part, expected in expected_parts.items():
        print(f"    {part}: {expected}")
    checks.append(False)
    redirect_ok = False

# Check 3: Google Cloud Console Configuration
print("\n3. GOOGLE CLOUD CONSOLE CONFIGURATION")
print("-" * 70)

if not redirect_ok:
    print("""
⚠️  YOU MUST REGISTER THIS REDIRECT URI IN GOOGLE CLOUD CONSOLE!

Steps:
1. Go to: https://console.cloud.google.com/apis/credentials
2. Find your OAuth 2.0 Client ID
3. Click to edit
4. In "Authorized redirect URIs", add:
   http://127.0.0.1:8000/api/v1/auth/google/callback
5. Click SAVE
    """)
else:
    print("""
✓ Make sure this is registered in Google Cloud Console:
  http://127.0.0.1:8000/api/v1/auth/google/callback
    """)

# Check 4: Files
print("\n4. REQUIRED FILES")
print("-" * 70)

required_files = [
    "app/main.py",
    "app/api/v1/endpoints/googleAuth.py",
    "app/service/oauth_state_manager.py",
    "../debugger-ui/app/login/page.js",
]

for file in required_files:
    file_path = Path(file)
    if file_path.exists():
        print(f"✓ {file}")
        checks.append(True)
    else:
        print(f"✗ {file} - NOT FOUND")
        checks.append(False)

# Summary
print("\n" + "=" * 70)
success_count = sum(checks)
total_count = len(checks)
print(f"SUMMARY: {success_count}/{total_count} checks passed")
print("=" * 70)

if all(checks):
    print("\n✓ ALL CHECKS PASSED! Ready to test OAuth flow.")
    print("\nNext steps:")
    print("1. Restart backend: python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000")
    print("2. Clear browser cookies")
    print("3. Go to http://localhost:3000/login")
    print("4. Click 'Continue with Google'")
    sys.exit(0)
else:
    print(f"\n✗ {total_count - success_count} checks FAILED!")
    print("Fix the issues above before testing.")
    sys.exit(1)
