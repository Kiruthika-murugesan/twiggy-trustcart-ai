"""Generate one persistent VAPID key in the existing root .env. Never print it."""
from pathlib import Path
import base64
from dotenv import dotenv_values, set_key
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

ROOT = Path(__file__).resolve().parents[1]
path = ROOT / ".env"
if not path.is_file():
    raise SystemExit("Existing root .env not found. Create it from .env.example first.")
values = dotenv_values(path)
existing = values.get("WEB_PUSH_PRIVATE_KEY")
if existing:
    try:
        key = serialization.load_der_private_key(
            base64.urlsafe_b64decode(existing + "=" * (-len(existing) % 4)), password=None
        )
        if not isinstance(key, ec.EllipticCurvePrivateKey) or not isinstance(key.curve, ec.SECP256R1):
            raise ValueError()
    except Exception:
        raise SystemExit("Existing Web Push key is invalid. No environment values were changed.")
    print("Existing Web Push signing key preserved.")
else:
    key = ec.generate_private_key(ec.SECP256R1())
    der = key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.TraditionalOpenSSL,
                            serialization.NoEncryption())
    set_key(str(path), "WEB_PUSH_PRIVATE_KEY", base64.urlsafe_b64encode(der).decode().rstrip("="), quote_mode="never")
    print("Generated a private Web Push signing key.")
if not values.get("WEB_PUSH_SUBJECT"):
    set_key(str(path), "WEB_PUSH_SUBJECT", "https://twiggy-trustcart-ai.vercel.app", quote_mode="never")
set_key(str(path), "WEB_PUSH_ENABLED", "true", quote_mode="never")
if not values.get("WEB_PUSH_DAILY_LIMIT"):
    set_key(str(path), "WEB_PUSH_DAILY_LIMIT", "300", quote_mode="never")
print("Web Push environment configured. Restart the backend.")
print("Copy WEB_PUSH_ENABLED, WEB_PUSH_PRIVATE_KEY and WEB_PUSH_SUBJECT from .env to Render.")
print("Never expose the private key in Git, logs, chats or Vercel frontend variables.")
