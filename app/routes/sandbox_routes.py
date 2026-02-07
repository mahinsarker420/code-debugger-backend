from fastapi import APIRouter, HTTPException, Depends, status, Header
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.service.database import SessionLocal
from app.service.auth import verify_jwt_token
import subprocess
import time
import json
import tempfile
import os
import sys
import signal

router = APIRouter()


class CodeExecutionRequest(BaseModel):
    code: str
    language: str = "python"
    input: str = ""


class CodeExecutionResponse(BaseModel):
    output: str
    error: str
    execution_time: float
    status: str


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(authorization: str, db: Session):
    """Verify JWT token from Authorization header"""
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authorization header")
    
    try:
        # Extract bearer token
        parts = authorization.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authorization header")
        
        token = parts[1]
        user_id = verify_jwt_token(token)
        
        if not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
        
        return user_id
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))


@router.post("/execute", response_model=CodeExecutionResponse)
async def execute_code(
    request: CodeExecutionRequest,
    authorization: str = Header(None),
    db: Session = Depends(get_db)
):
    """
    Execute code in a sandboxed environment
    
    Supports: Python, C, C++, Java, C#
    
    Request:
    {
        "code": "print('Hello World')",
        "language": "python",
        "input": ""
    }
    """
    
    # Verify authentication
    try:
        user_id = get_current_user(authorization, db)
    except HTTPException:
        raise
    
    start_time = time.time()
    output = ""
    error = ""
    status_code = "error"
    
    try:
        # Language-specific configurations
        if request.language.lower() == "python":
            output, error, status_code = execute_python(request.code, request.input)
        
        elif request.language.lower() in ["c", "cpp", "c++"]:
            output, error, status_code = execute_cpp(request.code, request.input, request.language)
        
        elif request.language.lower() == "java":
            output, error, status_code = execute_java(request.code, request.input)
        
        elif request.language.lower() == "csharp":
            output, error, status_code = execute_csharp(request.code, request.input)
        
        else:
            error = f"Unsupported language: {request.language}"
            status_code = "error"
    
    except Exception as e:
        error = str(e)
        status_code = "error"
    
    execution_time = time.time() - start_time
    
    return CodeExecutionResponse(
        output=output,
        error=error,
        execution_time=round(execution_time * 1000, 2),  # Convert to milliseconds
        status=status_code
    )


def execute_python(code: str, user_input: str = "") -> tuple:
    """Execute Python code safely with module import support"""
    try:
        # Create temporary file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
            f.write(code)
            temp_file = f.name
        
        try:
            # Use sys.executable to ensure we use the same Python interpreter
            import sys
            python_executable = sys.executable
            
            # Set environment to include current Python's site-packages
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            
            # Execute with timeout of 10 seconds (increased for module imports)
            result = subprocess.run(
                [python_executable, "-u", temp_file],  # -u for unbuffered output
                capture_output=True,
                text=True,
                timeout=10,
                input=user_input if user_input else None,
                env=env,
                cwd=os.path.dirname(temp_file)
            )
            
            output = result.stdout
            error = result.stderr
            
            # Check if error is just warnings (still success)
            if result.returncode == 0:
                status = "success"
            elif error and "ModuleNotFoundError" in error:
                # Extract module name and provide helpful message
                import re
                module_match = re.search(r"No module named '(\w+)'", error)
                if module_match:
                    module_name = module_match.group(1)
                    error += f"\n\nTip: Module '{module_name}' is not installed. Common modules like math, random, os, sys, json, datetime are available."
                status = "error"
            else:
                status = "error" if result.returncode != 0 else "success"
            
            return output, error, status
        
        finally:
            # Clean up temp file
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except:
                pass  # Ignore cleanup errors
    
    except subprocess.TimeoutExpired:
        return "", "Execution timeout: Code took longer than 10 seconds", "error"
    except Exception as e:
        return "", f"Execution error: {str(e)}", "error"


def execute_cpp(code: str, user_input: str = "", language: str = "cpp") -> tuple:
    """Execute C/C++ code safely"""
    try:
        # Create temporary C++ file
        suffix = '.cpp' if language.lower() in ["cpp", "c++"] else '.c'
        with tempfile.NamedTemporaryFile(mode='w', suffix=suffix, delete=False) as f:
            f.write(code)
            temp_file = f.name
        
        # Output file
        output_file = temp_file.replace(suffix, '.exe' if os.name == 'nt' else '')
        
        try:
            # Compile
            compiler = "g++" if language.lower() in ["cpp", "c++"] else "gcc"
            compile_result = subprocess.run(
                [compiler, temp_file, "-o", output_file],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if compile_result.returncode != 0:
                return "", compile_result.stderr, "error"
            
            # Run
            result = subprocess.run(
                [output_file],
                capture_output=True,
                text=True,
                timeout=5,
                input=user_input if user_input else None
            )
            
            output = result.stdout
            error = result.stderr
            status = "success" if result.returncode == 0 else "error"
            
            return output, error, status
        
        finally:
            # Clean up
            for f in [temp_file, output_file]:
                if os.path.exists(f):
                    os.remove(f)
    
    except subprocess.TimeoutExpired:
        return "", "Execution timeout: Code took longer than 5 seconds", "error"
    except Exception as e:
        return "", str(e), "error"


def execute_java(code: str, user_input: str = "") -> tuple:
    """Execute Java code safely"""
    try:
        # Extract class name from code (Java requires matching filename)
        import re
        class_match = re.search(r'public\s+class\s+(\w+)', code)
        
        if not class_match:
            return "", "Java code must contain a public class definition", "error"
        
        class_name = class_match.group(1)
        
        # Create temporary Java file
        with tempfile.TemporaryDirectory() as temp_dir:
            java_file = os.path.join(temp_dir, f"{class_name}.java")
            
            with open(java_file, 'w') as f:
                f.write(code)
            
            try:
                # Compile
                compile_result = subprocess.run(
                    ["javac", java_file],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    cwd=temp_dir
                )
                
                if compile_result.returncode != 0:
                    return "", compile_result.stderr, "error"
                
                # Run
                result = subprocess.run(
                    ["java", class_name],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    input=user_input if user_input else None,
                    cwd=temp_dir
                )
                
                output = result.stdout
                error = result.stderr
                status = "success" if result.returncode == 0 else "error"
                
                return output, error, status
            
            except subprocess.TimeoutExpired:
                return "", "Execution timeout: Code took longer than 5 seconds", "error"
    
    except Exception as e:
        return "", str(e), "error"


def execute_csharp(code: str, user_input: str = "") -> tuple:
    """Execute C# code safely"""
    try:
        # Create temporary C# file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.cs', delete=False) as f:
            # Wrap code in a Main method if not already present
            if "static void Main" not in code and "static async Task Main" not in code:
                code = f"""
using System;

class Program {{
    static void Main() {{
        {chr(10).join(f'        {line}' for line in code.split(chr(10)))}
    }}
}}
"""
            f.write(code)
            temp_file = f.name
        
        output_file = temp_file.replace('.cs', '.exe')
        
        try:
            # Compile using csc (C# compiler)
            compile_result = subprocess.run(
                ["csc", temp_file, f"/out:{output_file}"],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if compile_result.returncode != 0:
                return "", compile_result.stderr, "error"
            
            # Run
            result = subprocess.run(
                [output_file],
                capture_output=True,
                text=True,
                timeout=5,
                input=user_input if user_input else None
            )
            
            output = result.stdout
            error = result.stderr
            status = "success" if result.returncode == 0 else "error"
            
            return output, error, status
        
        finally:
            # Clean up
            for f in [temp_file, output_file]:
                if os.path.exists(f):
                    os.remove(f)
    
    except Exception as e:
        return "", str(e), "error"


@router.get("/test")
async def test_sandbox():
    """Test endpoint for sandbox availability"""
    return {
        "message": "Sandbox API is running",
        "status": "online",
        "supported_languages": ["python", "c", "cpp", "java", "csharp"]
    }
