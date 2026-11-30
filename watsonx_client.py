"""
watsonx_client.py — Optional IBM Granite (watsonx.ai) wrapper for CareBridge AI.

If WATSONX_API_KEY, WATSONX_PROJECT_ID, and WATSONX_URL are not set,
every call to query_granite() returns None immediately and the rule-based
fallback in each agent activates. The rest of the codebase never breaks
without credentials.
"""

import os

# ---------------------------------------------------------------------------
# Availability check — runs once at module load
# ---------------------------------------------------------------------------
_API_KEY = os.environ.get("WATSONX_API_KEY", "")
_PROJECT_ID = os.environ.get("WATSONX_PROJECT_ID", "")
_URL = os.environ.get("WATSONX_URL", "https://us-south.ml.cloud.ibm.com")

_sdk_available = False
try:
    from ibm_watsonx_ai import APIClient, Credentials  # type: ignore
    from ibm_watsonx_ai.foundation_models import ModelInference  # type: ignore
    _sdk_available = True
except ImportError:
    pass

#: True only when the SDK is installed AND all three env vars are present.
WATSONX_AVAILABLE: bool = _sdk_available and bool(_API_KEY) and bool(_PROJECT_ID)

_MODEL_ID = "ibm/granite-3-3-8b-instruct"
_client_instance = None


def _get_client():
    """Lazily initialise and cache the ModelInference client."""
    global _client_instance
    if _client_instance is None:
        credentials = Credentials(url=_URL, api_key=_API_KEY)
        api_client = APIClient(credentials=credentials, project_id=_PROJECT_ID)
        _client_instance = ModelInference(
            model_id=_MODEL_ID,
            api_client=api_client,
            params={
                "max_new_tokens": 512,
                "temperature": 0.0,
            },
        )
    return _client_instance


def query_granite(prompt: str) -> str | None:
    """
    Send *prompt* to IBM Granite and return the text response.

    Returns None when:
    - watsonx is not available (missing SDK or env vars), or
    - any runtime error occurs (bad credentials, network issue, etc.).

    Agents must handle the None return by falling back to rule-based logic.
    """
    if not WATSONX_AVAILABLE:
        return None
    try:
        model = _get_client()
        response = model.generate_text(prompt=prompt)
        return response if isinstance(response, str) else str(response)
    except Exception:
        return None
