from backend.app.core.security import create_access_token, decode_access_token
from backend.app.core.config import settings


def test_new_access_tokens_are_bound_to_the_mcp_resource():
    token = create_access_token("test-user-123")
    payload = decode_access_token(token)
    expected_resource = f"{settings.mcp_public_url.rstrip('/')}/mcp"

    assert payload["sub"] == "test-user-123"
    assert payload["type"] == "access"
    assert expected_resource in payload["aud"]
