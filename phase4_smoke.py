"""Read-only by default; optional order mode requires a fresh human confirmation."""
import argparse
import os
import uuid
import httpx
from dotenv import load_dotenv
load_dotenv()
p=argparse.ArgumentParser()
p.add_argument("--url",default="http://127.0.0.1:8000")
p.add_argument("--order",action="store_true",help="Use only against a local simulated dataset; may place a test order")
args=p.parse_args()
token=os.getenv("TWIGGY_TOKEN")
if not token: raise SystemExit("Set TWIGGY_TOKEN in this terminal (do not print it).")
chat_id=str(uuid.uuid4())
def ask(msg):
    r=httpx.post(args.url.rstrip("/")+"/api/genie/chat",headers={"Authorization":"Bearer "+token},
                 json={"message":msg,"chat_id":chat_id},timeout=180)
    r.raise_for_status()
    data=r.json()
    print("\nYou:",msg,"\nGenie:",data["reply"])
    print("Trace:",", ".join(f"{t['tool']}:{t['status']}" for t in data.get("trace",[])))
    return data
ask("yes") # must not call place_order on a fresh chat
d=ask("Find vegetarian food under 300 rupees within 30 minutes")
if args.order and d.get("options"):
    data=ask("Choose option 1")
    if data.get("confirmation") and input("Place this simulated order? Type yes: ").strip().lower()=="yes":
        data=ask("yes")
        if data.get("confirmation")=="high_value" and input("Confirm high-value simulated order? Type yes: ").strip().lower()=="yes": data=ask("yes")
        if data.get("order"): ask("Track my last order")
