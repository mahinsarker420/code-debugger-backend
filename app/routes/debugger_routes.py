"""
Debugger Routes - Real-time code debugging with breakpoints
Supports: Python debugging with pdb integration
"""

from fastapi import APIRouter, HTTPException, Depends, Header, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import subprocess
import tempfile
import os
import json
import sys
import re
import inspect
import textwrap
from app.service.database import get_db
from app.models import User

router = APIRouter()

# ==================== Debug Health Check ====================

@router.get("/health")
async def health_check():
    """Health check endpoint - no auth required"""
    return {
        "status": "healthy",
        "service": "debugger",
        "version": "1.0.0"
    }

@router.get("/test-connection")
async def test_connection():
    """Test connection endpoint - no auth required"""
    return {
        "status": "connected",
        "message": "Backend is reachable",
        "cors_status": "enabled"
    }

# ==================== Request/Response Models ====================

class DebugStartRequest(BaseModel):
    code: str
    language: str
    breakpoints: List[int] = []
    input: Optional[str] = ""

class BreakpointInfo(BaseModel):
    line: int
    condition: Optional[str] = None
    hit_count: int = 0

class VariableInfo(BaseModel):
    name: str
    value: str
    type: str
    scope: str = "local"

class StackFrame(BaseModel):
    function: str
    line: int
    file: str
    locals: Dict[str, Any] = {}

class DebugState(BaseModel):
    session_id: str
    status: str  # "running", "paused", "stopped"
    current_line: Optional[int] = None
    current_index: Optional[int] = None
    breakpoints: List[BreakpointInfo] = []
    variables: List[VariableInfo] = []
    call_stack: List[StackFrame] = []
    console_output: List[Dict[str, str]] = []
    error: Optional[str] = None
    trace: List[Dict[str, Any]] = []

class DebugControlRequest(BaseModel):
    session_id: str
    action: str  # "continue", "step_over", "step_into", "step_out", "stop"

class BreakpointRequest(BaseModel):
    session_id: str
    line: int
    condition: Optional[str] = None

# ==================== In-Memory Debug Sessions ====================

# Store active debug sessions (in production, use Redis or database)
debug_sessions: Dict[str, Dict] = {}
MAX_TRACE_EVENTS = 2000

# ==================== Helper Functions ====================

def get_current_user(authorization: str, db: Session) -> User:
    """Extract user from JWT token"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authorization header"
        )
    
    token = authorization.split(" ")[1]
    
    # Import JWT verification here to avoid circular imports
    from app.service.auth import verify_jwt_token
    
    try:
        payload = verify_jwt_token(token)
        user_id = payload.get("user_id")
        
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload - no user_id"
            )
        
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found in database"
            )
        
        return user
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Token verification error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token verification failed: {str(e)}"
        )
        return user
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token verification failed: {str(e)}"
        )

def create_python_debugger_script(code: str, breakpoints: List[int], input_data: str = "") -> str:
    """Create a Python script that runs with pdb and captures debug info"""
    
    # Escape quotes in code and input
    escaped_code = code.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')
    escaped_input = input_data.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')
    
    template = textwrap.dedent('''
import sys
import io
import json
import traceback
import os
import inspect
from contextlib import redirect_stdout, redirect_stderr

            def safe_repr(obj):
                """Safely convert object to string representation"""
                try:
                    return repr(obj)
                except:
                    return f"<{type(obj).__name__} object>"

            def get_variable_type(obj):
                """Get the type name of an object"""
                return type(obj).__name__

MAX_TRACE_EVENTS = __MAX_TRACE_EVENTS__
TARGET_FILENAME = "main.py"

            def snapshot_locals(frame):
                """Capture local variables in a safe format"""
                variables = []
                for var_name, var_value in frame.f_locals.items():
                    if not var_name.startswith('__'):
                        variables.append({
                            "name": var_name,
                            "value": safe_repr(var_value),
                            "type": get_variable_type(var_value),
                            "scope": "local"
                        })
                return variables

            def snapshot_stack(frame):
                """Capture call stack frames"""
                stack = []
                current = frame
                while current:
                    stack.append({
                        "function": current.f_code.co_name,
                        "line": current.f_lineno,
                        "file": os.path.basename(current.f_code.co_filename),
                        "locals": {}
                    })
                    current = current.f_back
                return stack

            trace_events = []

            def tracefunc(frame, event, arg):
                if event != "line":
                    return tracefunc
                if frame.f_code.co_filename != TARGET_FILENAME:
                    return tracefunc
                if len(trace_events) >= MAX_TRACE_EVENTS:
                    return tracefunc
                trace_events.append({
                    "line": frame.f_lineno,
                    "locals": snapshot_locals(frame),
                    "stack": snapshot_stack(frame)
                })
                return tracefunc

            def execute_with_debugging():
                """Execute code and capture debugging information"""
                
                code = """__ESCAPED_CODE__"""
                breakpoints = __BREAKPOINTS__
                user_input = """__ESCAPED_INPUT__"""
                
                # Prepare execution environment
                stdout_capture = io.StringIO()
                stderr_capture = io.StringIO()
                
                debug_info = {{
                    "status": "completed",
                    "current_line": None,
                    "current_index": None,
                    "breakpoints": [{{
                        "line": bp,
                        "condition": None,
                        "hit_count": 0
                    }} for bp in breakpoints],
                    "variables": [],
                    "call_stack": [],
                    "console_output": [],
                    "error": None,
                    "trace": []
                }}
                
                try:
                    # Setup stdin if user provided input
                    if user_input:
                        sys.stdin = io.StringIO(user_input)
                    
                    # Execute code with output capture
                    with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
                        # Use same namespace for globals and locals at module level
                        # This ensures functions defined at module level are accessible
                        exec_namespace = {{'__name__': '__main__', '__builtins__': __builtins__}}
                        
                        # Execute the code with tracing
                        compiled = compile(code, TARGET_FILENAME, "exec")
                        sys.settrace(tracefunc)
                        try:
                            exec(compiled, exec_namespace, exec_namespace)
                        finally:
                            sys.settrace(None)
                        
                        # Capture variables after execution
                        for var_name, var_value in exec_namespace.items():
                            if not var_name.startswith('__') and var_name not in ['__builtins__', '__name__']:
                                debug_info["variables"].append({{
                                    "name": var_name,
                                    "value": safe_repr(var_value),
                                    "type": get_variable_type(var_value),
                                    "scope": "global"
                                }})
                    
                    # Get stdout/stderr
                    stdout_text = stdout_capture.getvalue()
                    stderr_text = stderr_capture.getvalue()
                    
                    if stdout_text:
                        for line in stdout_text.splitlines():
                            debug_info["console_output"].append({{"type": "stdout", "text": line}})
                    
                    if stderr_text:
                        for line in stderr_text.splitlines():
                            debug_info["console_output"].append({{"type": "stderr", "text": line}})
                    
                    # Add debug log
                    debug_info["console_output"].insert(0, {{"type": "log", "text": "Execution completed successfully"}})
                    
                    # Attach trace data and initialize paused state
                    debug_info["trace"] = trace_events
                    if trace_events:
                        # Find first breakpoint in trace, or start at 0
                        start_index = 0
                        if breakpoints:
                            for i, event in enumerate(trace_events):
                                if event["line"] in breakpoints:
                                    start_index = i
                                    break
                        
                        debug_info["status"] = "paused"
                        debug_info["current_index"] = start_index
                        debug_info["current_line"] = trace_events[start_index]["line"]
                        debug_info["variables"] = trace_events[start_index]["locals"]
                        debug_info["call_stack"] = trace_events[start_index]["stack"]
                
                except Exception as e:
                    error_trace = traceback.format_exc()
                    debug_info["status"] = "error"
                    debug_info["error"] = str(e)
                    debug_info["console_output"].append({{"type": "stderr", "text": error_trace}})
                    debug_info["trace"] = trace_events
                    if trace_events:
                        # Find first breakpoint in trace, or start at 0
                        start_index = 0
                        if breakpoints:
                            for i, event in enumerate(trace_events):
                                if event["line"] in breakpoints:
                                    start_index = i
                                    break
                        
                        debug_info["current_index"] = start_index
                        debug_info["current_line"] = trace_events[start_index]["line"]
                        debug_info["variables"] = trace_events[start_index]["locals"]
                        debug_info["call_stack"] = trace_events[start_index]["stack"]
                    
                    # Try to capture variables even on error
                    try:
                        frame = sys.exc_info()[2].tb_frame
                        while frame:
                            for var_name, var_value in frame.f_locals.items():
                                if not var_name.startswith('__'):
                                    debug_info["variables"].append({{
                                        "name": var_name,
                                        "value": safe_repr(var_value),
                                        "type": get_variable_type(var_value),
                                        "scope": "local"
                                    }})
                            frame = frame.f_back
                    except:
                        pass
                
                # Output JSON result
                print("__DEBUG_RESULT_START__")
                print(json.dumps(debug_info))
                print("__DEBUG_RESULT_END__")

if __name__ == "__main__":
    execute_with_debugging()
''')
    template = template.replace("\n            ", "\n")
    template = template.replace("{{", "{").replace("}}", "}")

    debugger_script = (
        template
        .replace("__MAX_TRACE_EVENTS__", str(MAX_TRACE_EVENTS))
        .replace("__ESCAPED_CODE__", escaped_code)
        .replace("__BREAKPOINTS__", str(breakpoints))
        .replace("__ESCAPED_INPUT__", escaped_input)
    )
                
    return debugger_script

def execute_python_with_debugging(code: str, breakpoints: List[int], input_data: str = "") -> Dict:
    """Execute Python code and capture debugging information with module support"""
    
    # Create debugger script
    debugger_script = create_python_debugger_script(code, breakpoints, input_data)
    
    # Write to temporary file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
        f.write(debugger_script)
        temp_file = f.name
    
    try:
        # Set environment to include current Python's site-packages
        env = os.environ.copy()
        env['PYTHONIOENCODING'] = 'utf-8'
        env['PYTHONUNBUFFERED'] = '1'  # Ensure unbuffered output
        
        # Execute with timeout using the same Python interpreter
        result = subprocess.run(
            [sys.executable, "-u", temp_file],  # -u for unbuffered output
            capture_output=True,
            text=True,
            timeout=10,
            encoding='utf-8',
            errors='replace',
            env=env,
            cwd=os.path.dirname(temp_file)
        )
        
        # Extract debug info from output
        output = result.stdout
        
        # Check for module import errors
        if result.returncode != 0 and result.stderr:
            error_msg = result.stderr
            if "ModuleNotFoundError" in error_msg:
                import re
                module_match = re.search(r"No module named '(\w+)'", error_msg)
                if module_match:
                    module_name = module_match.group(1)
                    error_msg += f"\n\nTip: Module '{module_name}' is not installed. Standard library modules like math, random, os, sys, json, datetime are available."
            
            return {
                "status": "error",
                "error": error_msg,
                "console_output": [
                    {"type": "stderr", "text": error_msg}
                ],
                "variables": [],
                "call_stack": [],
                "breakpoints": [],
                "trace": []
            }
        
        if "__DEBUG_RESULT_START__" in output and "__DEBUG_RESULT_END__" in output:
            json_start = output.find("__DEBUG_RESULT_START__") + len("__DEBUG_RESULT_START__")
            json_end = output.find("__DEBUG_RESULT_END__")
            json_data = output[json_start:json_end].strip()
            
            try:
                debug_info = json.loads(json_data)
                return debug_info
            except json.JSONDecodeError as e:
                return {
                    "status": "error",
                    "error": f"Failed to parse debug info: {str(e)}",
                    "console_output": [
                        {"type": "stderr", "text": output},
                        {"type": "stderr", "text": result.stderr}
                    ],
                    "variables": [],
                    "call_stack": [],
                    "breakpoints": []
                }
        else:
            # No debug markers found
            return {
                "status": "error",
                "error": "Debug information not captured",
                "console_output": [
                    {"type": "stdout", "text": output if output else "No output"},
                    {"type": "stderr", "text": result.stderr if result.stderr else ""}
                ],
                "variables": [],
                "call_stack": [],
                "breakpoints": []
            }
    
    except subprocess.TimeoutExpired:
        return {
            "status": "timeout",
            "error": "Execution timeout (10 seconds limit)",
            "console_output": [{"type": "stderr", "text": "Timeout: Code execution exceeded time limit"}],
            "variables": [],
            "call_stack": [],
            "breakpoints": []
        }
    
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "console_output": [{"type": "stderr", "text": f"Execution error: {str(e)}"}],
            "variables": [],
            "call_stack": [],
            "breakpoints": []
        }
    
    finally:
        # Cleanup temp file
        try:
            os.remove(temp_file)
        except:
            pass

def _build_state_from_session(session: Dict) -> Dict:
    """Build a DebugState response from stored session + trace index"""
    debug_info = session.get("debug_info", {})
    trace = debug_info.get("trace", []) or []
    current_index = session.get("current_index")

    state = dict(debug_info)

    if trace:
        if current_index is None:
            current_index = 0
        current_index = max(0, min(current_index, len(trace) - 1))
        session["current_index"] = current_index

        event = trace[current_index]
        state["current_index"] = current_index
        state["current_line"] = event.get("line")
        state["variables"] = event.get("locals", [])
        state["call_stack"] = event.get("stack", [])
        state["status"] = "paused" if current_index < len(trace) - 1 else "stopped"
    else:
        state["status"] = state.get("status", "stopped")

    return state

# ==================== API Endpoints ====================

@router.post("/start", response_model=DebugState)
async def start_debugging(
    request: DebugStartRequest,
    authorization: str = Header(None),
    db: Session = Depends(get_db)
):
    """
    Start a new debugging session
    Executes code with breakpoints and captures debug information
    Supports: Python, C, C++, Java
    """
    
    # Verify authentication
    user = get_current_user(authorization, db)
    
    # Validate language - Only Python is currently supported
    language = request.language.lower()
    
    if language != "python":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Language '{request.language}' not supported. Only Python is currently supported. Other languages will be added in future updates."
        )
    
    # Validate code
    if not request.code or not request.code.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Code cannot be empty"
        )
    
    # Generate session ID
    import uuid
    session_id = str(uuid.uuid4())
    
    # Execute Python debugging
    try:
        debug_info = execute_python_with_debugging(
            request.code,
            request.breakpoints,
            request.input or ""
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Debugging failed: {str(e)}"
        )
    
    # Add session ID
    debug_info["session_id"] = session_id
    
    # Store session
    debug_sessions[session_id] = {
        "user_id": user.id,
        "code": request.code,
        "language": request.language,
        "debug_info": debug_info,
        "current_index": debug_info.get("current_index"),
        "created_at": __import__("datetime").datetime.now().isoformat()
    }
    
    return _build_state_from_session(debug_sessions[session_id])

@router.get("/state/{session_id}", response_model=DebugState)
async def get_debug_state(
    session_id: str,
    authorization: str = Header(None),
    db: Session = Depends(get_db)
):
    """
    Get current state of a debug session
    """
    
    # Verify authentication
    user = get_current_user(authorization, db)
    
    # Check session exists
    if session_id not in debug_sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Debug session not found"
        )
    
    session = debug_sessions[session_id]
    
    # Verify ownership
    if session["user_id"] != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this debug session"
        )
    
    return _build_state_from_session(session)

@router.post("/control")
async def control_debugger(
    request: DebugControlRequest,
    authorization: str = Header(None),
    db: Session = Depends(get_db)
):
    """
    Control debugger execution (step, continue, stop)
    Note: Currently Python debugging is synchronous, so this returns the final state
    """
    
    # Verify authentication
    user = get_current_user(authorization, db)
    
    # Check session exists
    if request.session_id not in debug_sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Debug session not found"
        )
    
    session = debug_sessions[request.session_id]
    
    # Verify ownership
    if session["user_id"] != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to control this debug session"
        )
    
    # Handle control actions
    if request.action == "stop":
        # Remove session
        del debug_sessions[request.session_id]
        return {"message": "Debug session stopped", "status": "stopped"}

    trace = session["debug_info"].get("trace", []) or []
    if not trace:
        return _build_state_from_session(session)

    current_index = session.get("current_index")
    if current_index is None:
        current_index = 0

    if request.action == "step_back":
        current_index = max(0, current_index - 1)
    elif request.action in ["step_over", "step_into"]:
        current_index = min(len(trace) - 1, current_index + 1)
    elif request.action == "continue":
        breakpoint_lines = set()
        for bp in session["debug_info"].get("breakpoints", []):
            if isinstance(bp, dict) and "line" in bp:
                breakpoint_lines.add(bp["line"])
        if breakpoint_lines:
            next_index = None
            for i in range(current_index + 1, len(trace)):
                if trace[i].get("line") in breakpoint_lines:
                    next_index = i
                    break
            if next_index is not None:
                current_index = next_index
            else:
                current_index = len(trace) - 1
        else:
            current_index = len(trace) - 1

    session["current_index"] = current_index
    return _build_state_from_session(session)

@router.delete("/session/{session_id}")
async def delete_session(
    session_id: str,
    authorization: str = Header(None),
    db: Session = Depends(get_db)
):
    """
    Delete a debug session
    """
    
    # Verify authentication
    user = get_current_user(authorization, db)
    
    # Check session exists
    if session_id not in debug_sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Debug session not found"
        )
    
    session = debug_sessions[session_id]
    
    # Verify ownership
    if session["user_id"] != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this debug session"
        )
    
    # Delete session
    del debug_sessions[session_id]
    
    return {"message": "Debug session deleted", "session_id": session_id}

@router.get("/sessions")
async def list_sessions(
    authorization: str = Header(None),
    db: Session = Depends(get_db)
):
    """
    List all debug sessions for current user
    """
    
    # Verify authentication
    user = get_current_user(authorization, db)
    
    # Filter sessions by user
    user_sessions = []
    for session_id, session_data in debug_sessions.items():
        if session_data["user_id"] == user.id:
            user_sessions.append({
                "session_id": session_id,
                "language": session_data["language"],
                "status": session_data["debug_info"]["status"],
                "created_at": session_data["created_at"]
            })
    
    return {"sessions": user_sessions, "total": len(user_sessions)}
