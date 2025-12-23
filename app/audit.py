import json
from datetime import datetime
from typing import Any

from app.db import SessionLocal
from app.models import McpAuditLog

def log_mcp_action(
    tool_name: str,
    input_payload: Any,
    output_payload: Any,
    invoked_by: str = "mcp",
):
    """
    Persist every MCP tool invocation.
    This function must NEVER raise.
    """
    db = SessionLocal()

    try:
        log = McpAuditLog(
            tool_name=tool_name,
            input_payload=json.dumps(input_payload, default=str),
            output_payload=json.dumps(output_payload, default=str),
            invoked_by=invoked_by,
            invoked_at=datetime.utcnow(),
        )
        db.add(log)
        db.commit()
    except Exception as e:
        # Never break MCP flow because of audit failure
        db.rollback()
        print(f"[AUDIT WARNING] {e}")
    finally:
        db.close()
