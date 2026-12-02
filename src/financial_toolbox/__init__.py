"""financial-toolbox: reusable financial-analysis tools exposed as an MCP server."""

import os as _os

# The vendored SEC client reads SEC_USER_AGENT at import time; reuse SEC_IDENTITY if that is what's set.
if _os.environ.get("SEC_IDENTITY") and not _os.environ.get("SEC_USER_AGENT"):
    _os.environ["SEC_USER_AGENT"] = _os.environ["SEC_IDENTITY"]

__version__ = "0.1.0"
