---
name: osintgpt-helper-tool-adapter-builder
description: >-
  Developer skill for authoring, testing, and integrating new verified tool adapters
  into OsintGpt. Covers subprocess execution safety, timeout management, stdin isolation,
  evidence schema normalization, and tool catalogue synchronization.
  Triggers on: 'add tool', 'build adapter', 'new osint tool', 'integrate tool',
  'adapter builder', 'tool catalogue', or when creating adapters in app/tools/adapters/.
domain: development
composable: true
---

# osintgpt-helper-tool-adapter-builder

This skill guides engineers and agents in creating, validating, and registering new tool adapters inside the **OsintGpt** framework (`app/tools/adapters/`).

---

## 1. Adapter Contract Architecture

Every adapter in OsintGpt must inherit from or implement the standard asynchronous execution pattern:

```mermaid
sequenceDiagram
    participant Agent as Gemini Brain / Chat Service
    participant Registry as OSINT_ADAPTERS Registry
    participant Adapter as Tool Adapter (e.g. holehe_adapter.py)
    participant Subprocess as Local CLI Tool / REST API
    
    Agent->>Registry: get_adapter(tool_name)
    Registry-->>Agent: Adapter Instance
    Agent->>Adapter: execute(target, target_type, **kwargs)
    Adapter->>Subprocess: Safe Subprocess Execution (with timeout)
    Subprocess-->>Adapter: Raw stdout / JSON
    Adapter->>Adapter: Normalize to Evidence Schema
    Adapter-->>Agent: Normalized ToolResult
```

---

## 2. Standard Adapter Template

Create the adapter at `app/tools/adapters/{tool_name}_adapter.py`:

```python
"""Adapter for {Tool Name} OSINT tool."""

import asyncio
import logging
from typing import Any, Dict, List
from app.tools.registry import BaseToolAdapter

logger = logging.getLogger(__name__)

class ToolNameAdapter(BaseToolAdapter):
    name = "tool_name"
    display_name = "Tool Display Name"
    category = "social"  # email | username | phone | domain | infra | crypto
    supported_types = ["username"]  # Types of selectors it accepts
    
    async def execute(self, target: str, target_type: str, timeout_seconds: int = 30) -> Dict[str, Any]:
        """Execute the tool safely and return normalized intelligence."""
        if target_type not in self.supported_types:
            return {"status": "error", "error": f"Unsupported target type: {target_type}"}
            
        cmd = ["tool_cli", "--flag", target]
        
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout_seconds)
            raw_out = stdout.decode("utf-8", errors="ignore")
            
            # Parse output
            discovered_items = self._parse_output(raw_out)
            
            return {
                "status": "success",
                "target": target,
                "target_type": target_type,
                "findings": discovered_items,
                "count": len(discovered_items),
                "raw": raw_out
            }
        except asyncio.TimeoutError:
            logger.warning(f"Timeout executing {self.name} for {target}")
            return {"status": "timeout", "error": f"Execution exceeded {timeout_seconds}s"}
        except Exception as e:
            logger.error(f"Error executing {self.name}: {e}")
            return {"status": "error", "error": str(e)}

    def _parse_output(self, raw: str) -> List[Dict[str, Any]]:
        # Implement custom parser
        return []
```

---

## 3. Registering the Tool in OsintGpt

1. **Register in `app/tools/registry.py`**:
   ```python
   from app.tools.adapters.tool_name_adapter import ToolNameAdapter

   OSINT_ADAPTERS["tool_name"] = ToolNameAdapter()
   ```

2. **Synchronize in `app/catalogue/tool_catalogue.py`**:
   Update the catalogue entry for the tool from `"integration_type": "catalogue_only"` to `"integration_type": "verified_adapter"`.
   Ensure `validate_gemini_tool_call("tool_name")` returns `True`.

3. **Wire Telemetry in `app/templates/chat.html` & `app/static/js/chat.js`**:
   Add telemetry card to the Live Recon Hub so real-time status pulses green when the tool runs.
