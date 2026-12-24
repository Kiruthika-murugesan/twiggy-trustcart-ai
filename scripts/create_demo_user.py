"""Create a deliberately public, synthetic judge account on your own API."""
import argparse
import httpx

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--base-url", default="http://127.0.0.1:8000")
args = parser.parse_args()
credentials = {"email": "judge-demo@example.com", "password": "TwiggyDemo2026!"}
profile = {"full_name": "Judge Demo", "address": "Demo only", "city": "Chennai",
           "diet": "veg", "allergens": [], "default_budget": 500}
with httpx.Client(base_url=args.base_url.rstrip("/"), timeout=90) as client:
    response = client.post("/api/auth/signup", json={**credentials, "profile": profile})
    if response.status_code not in (201, 409):
        raise SystemExit(f"Demo signup failed: HTTP {response.status_code}")
    response = client.post("/api/auth/login", json=credentials)
    response.raise_for_status()
    print("Demo login verified. Email: judge-demo@example.com; password: TwiggyDemo2026!")
