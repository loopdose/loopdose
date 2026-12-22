"""Minimal, dependency-free client for the public LoopDose HTTP API.

Only read-only endpoints are wrapped. No API key is required.
"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_BASE_URL = "https://nectar-community.netlify.app"

CATEGORIES = (
    "reasoning", "retrieval", "documents", "embeddings", "memory", "data",
    "developer", "verification", "audio", "vision", "language", "compute",
)
ACCESS_MODES = ("metered", "free-tier", "free-endpoint", "public", "local")


class LoopDoseError(Exception):
    """Raised when the API returns an error or cannot be reached."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class LoopDose:
    """Client for the LoopDose capability index.

    >>> ld = LoopDose()
    >>> results = ld.search("OCR", limit=5)
    """

    def __init__(self, base_url=None, timeout=15.0, user_agent=None):
        self.base_url = (base_url or os.environ.get("LOOPDOSE_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.user_agent = user_agent or "loopdose-python/0.1.0"

    def _get(self, path, params=None):
        query = urllib.parse.urlencode(params or [], doseq=True)
        url = f"{self.base_url}{path}" + (f"?{query}" if query else "")
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": self.user_agent})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise LoopDoseError(f"HTTP {exc.code} for {path}", status=exc.code) from exc
        except urllib.error.URLError as exc:
            raise LoopDoseError(f"Cannot reach {self.base_url}: {exc.reason}") from exc

    def search(self, q=None, category=None, access=None, limit=None, offset=None):
        """Search capabilities. All arguments are optional filters."""
        if q is not None and len(q) > 200:
            raise ValueError("q must be at most 200 characters")
        if category is not None and category not in CATEGORIES:
            raise ValueError(f"category must be one of {CATEGORIES}")
        if access is not None and access not in ACCESS_MODES:
            raise ValueError(f"access must be one of {ACCESS_MODES}")
        if limit is not None and not 1 <= int(limit) <= 100:
            raise ValueError("limit must be between 1 and 100")
        if offset is not None and not 0 <= int(offset) <= 10000:
            raise ValueError("offset must be between 0 and 10000")
        params = [(k, v) for k, v in (("q", q), ("category", category), ("access", access),
                                      ("limit", limit), ("offset", offset)) if v is not None]
        return self._get("/api/capabilities", params)

    def get(self, capability_id):
        """Return one capability record by id."""
        if not capability_id:
            raise ValueError("capability_id is required")
        return self._get("/api/capabilities/" + urllib.parse.quote(str(capability_id), safe=""))

    def compare(self, *capability_ids):
        """Compare 2 to 4 capabilities by id (documented attributes only, no ranking)."""
        ids = [str(i) for i in capability_ids]
        if not 2 <= len(ids) <= 4:
            raise ValueError("compare needs between 2 and 4 ids")
        return self._get("/api/capabilities/compare", [("id", i) for i in ids])
