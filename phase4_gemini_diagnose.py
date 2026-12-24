"""Run from the project root with the existing virtual environment active.
One real Gemini request; no MCP, cart, database or order actions.
"""
import asyncio
import sys

from backend.app.services.genie import GenieError, plan, explicit_limits

async def main():
    prompt = "Find vegetarian food under ₹300 within 30 minutes"
    try:
        intent = await plan(prompt, {})
        intent = explicit_limits(prompt, intent)
        print("Gemini response decoded successfully.")
        print(f"Action: {intent.action}")
        print(f"Diet: {intent.diet}")
        print(f"Budget (INR): {intent.budget}")
        print(f"ETA (minutes): {intent.eta}")
        if (intent.action, intent.diet, intent.budget, intent.eta) == ("search", "veg", 300, 30):
            print("PASS: Gemini understood the test request. No tools were called.")
            return 0
        print("FAIL: Gemini returned an unexpected intent for the test request.")
        return 1
    except GenieError as exc:
        print("FAIL:", exc)
        return 1

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
