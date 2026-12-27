"""Regression tests for the simulated wallet. No live database or payments."""
from copy import deepcopy
from unittest.mock import MagicMock
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from backend.app.services import commerce as c
from backend.app.schemas.auth import DemoWalletTopUp

UID = "person-a"
RESTAURANT = {"id":"R1","name":"Test Kitchen","city":"Chennai","is_open":True,
              "open_hours":"00:00-23:59","lat":13.08,"lng":80.27}
DISH = {"id":"D1","restaurant_id":"R1","name":"Idli","veg_type":"veg",
        "jain_friendly":True,"allergens":[],"price":150,"rating":4,
        "prep_minutes":10,"spice_level":0}

@pytest.fixture
def ledger(monkeypatch):
    db=MagicMock()
    user={"user_id":UID,"profile":{"city":"Chennai","diet":"veg","allergens":[],"default_budget":500}}
    items=[{"dish_id":"D1","restaurant_id":"R1","quantity":2}]
    entries=[]; previews={}
    db.users.find_one.side_effect=lambda *a,**kw:deepcopy(user)
    def credit(query,update,**kw):
        assert query=={"user_id":UID}
        user["demo_wallet_credit"]=user.get("demo_wallet_credit",0)+update["$inc"]["demo_wallet_credit"]
        return deepcopy(user)
    db.users.find_one_and_update.side_effect=credit
    def aggregate(pipeline):
        query=pipeline[0]["$match"]
        assert query=={"user_id":UID,"demo_wallet_charged":True,"status":{"$ne":"CANCELLED"}}
        total=sum(o["total"] for o in entries if o["user_id"]==UID and o.get("demo_wallet_charged") is True and o["status"]!="CANCELLED")
        return iter([{"spent":total}])
    db.orders.aggregate.side_effect=aggregate
    db.orders.insert_one.side_effect=lambda o:entries.append(deepcopy(o))
    def find_order(query,*args):
        return next((deepcopy(o) for o in entries if o["order_id"]==query["order_id"] and o["user_id"]==query["user_id"]),None)
    db.orders.find_one.side_effect=find_order
    def cancel(query,update):
        o=next((o for o in entries if o["user_id"]==query["user_id"] and o["order_id"]==query["order_id"] and o["status"] in query["status"]["$in"]),None)
        if o:
            o.update(update["$set"]);o["timeline"].append(update["$push"]["timeline"])
        return MagicMock(modified_count=int(o is not None))
    db.orders.update_one.side_effect=cancel
    def invalidate(query,update):
        for p in previews.values():
            if p["user_id"]==query["user_id"] and p["consumed_at"] is None:p.update(update["$set"])
    db.confirmations.update_many.side_effect=invalidate
    db.confirmations.insert_one.side_effect=lambda p:previews.update({p["confirmation_id"]:deepcopy(p)})
    def find_preview(query,*args):
        p=previews.get(query["confirmation_id"])
        if p and p["user_id"]==query["user_id"] and p["consumed_at"] is None and p["expires_at"]>query["expires_at"]["$gt"]:return deepcopy(p)
    db.confirmations.find_one.side_effect=find_preview
    def consume(query,update,**kw):
        p=find_preview(query)
        if p:previews[query["confirmation_id"]].update(update["$set"])
        return p
    db.confirmations.find_one_and_update.side_effect=consume
    def save(uid,new_items):
        assert uid==UID
        items[:]=deepcopy(new_items);invalidate({"user_id":UID},{"$set":{"consumed_at":c.utcnow()}})
    monkeypatch.setattr(c,"db",db)
    monkeypatch.setattr(c,"restaurant_is_open",lambda r:True)
    monkeypatch.setattr(c,"get_restaurant_or_404",lambda rid:RESTAURANT)
    monkeypatch.setattr(c,"get_dish_or_404",lambda did:DISH)
    monkeypatch.setattr(c,"cart_items_for_user",lambda u:deepcopy(items))
    monkeypatch.setattr(c,"save_cart",save)
    return db,user,items,entries,previews

def test_unfunded_existing_user_legacy_checkout_unchanged(ledger):
    db,user,items,entries,previews=ledger
    assert c.get_wallet(user)=={"enabled":False,"balance":0,"credited":0,"spent":0}
    p=c.preview_order(user)
    o=c.place_order(user,p["confirmation_id"],False)
    assert o["demo_wallet_charged"] is False
    db.orders.aggregate.assert_not_called()

def test_user_sets_balance_and_insufficient_preview_never_creates_confirmation(ledger):
    db,user,items,entries,previews=ledger
    assert c.top_up_wallet(user,200)["balance"]==200
    with pytest.raises(HTTPException) as e:c.preview_order(user)
    assert e.value.status_code==409 and "shortfall ₹100" in e.value.detail
    assert not previews and not entries

def test_confirmed_order_charges_once_and_exact_balance_allowed(ledger):
    db,user,items,entries,previews=ledger
    c.top_up_wallet(user,300);p=c.preview_order(user)
    assert c.get_wallet(user)["balance"]==300
    o=c.place_order(user,p["confirmation_id"],False)
    assert o["demo_wallet_charged"] is True
    assert c.get_wallet(user)["balance"]==0
    with pytest.raises(HTTPException):c.place_order(user,p["confirmation_id"],False)
    assert len(entries)==1 and c.get_wallet(user)["spent"]==300
    items.append({"dish_id":"D1","restaurant_id":"R1","quantity":1})
    with pytest.raises(HTTPException):c.preview_order(user)
    assert len(entries)==1

def test_recheck_at_place_blocks_stale_balance_without_consuming(ledger):
    db,user,items,entries,previews=ledger
    c.top_up_wallet(user,500);p=c.preview_order(user)
    # Simulate an independent confirmed debit after this preview.
    entries.append({"user_id":UID,"demo_wallet_charged":True,"total":300,"status":"PLACED"})
    with pytest.raises(HTTPException) as e:c.place_order(user,p["confirmation_id"],False)
    assert "shortfall ₹100" in e.value.detail
    assert previews[p["confirmation_id"]]["consumed_at"] is None
    assert len(entries)==1

def test_topup_invalidates_old_confirmation_and_cancellation_restores_balance(ledger):
    db,user,items,entries,previews=ledger
    c.top_up_wallet(user,300);old=c.preview_order(user)
    assert c.top_up_wallet(user,200)["balance"]==500
    with pytest.raises(HTTPException):c.place_order(user,old["confirmation_id"],False)
    o=c.place_order(user,c.preview_order(user)["confirmation_id"],False)
    assert c.get_wallet(user)["balance"]==200
    cancelled=c.cancel_owned_order(user,o["order_id"])
    assert cancelled["status"]=="CANCELLED"
    assert c.get_wallet(user)["balance"]==500
    with pytest.raises(HTTPException):c.cancel_owned_order(user,o["order_id"])
    assert c.get_wallet(user)["balance"]==500

def test_other_user_and_nonwallet_orders_do_not_debit(ledger):
    db,user,items,entries,previews=ledger
    c.top_up_wallet(user,500)
    entries.extend([{"user_id":"other","demo_wallet_charged":True,"total":300,"status":"PLACED"},
                    {"user_id":UID,"demo_wallet_charged":False,"total":300,"status":"DELIVERED"},
                    {"user_id":UID,"demo_wallet_charged":True,"total":300,"status":"CANCELLED"}])
    assert c.get_wallet(user)["balance"]==500

@pytest.mark.parametrize("bad",[-1,0,True,1.5,"500",100001])
def test_bad_topup_rejected(bad,ledger):
    db,user,*_=ledger
    with pytest.raises(ValidationError):DemoWalletTopUp(amount=bad)
    with pytest.raises(HTTPException):c.top_up_wallet(user,bad)
    db.users.find_one_and_update.assert_not_called()

def test_high_value_with_wallet_still_needs_additional_ack(ledger):
    db,user,items,entries,previews=ledger
    items[0]["quantity"]=15
    c.top_up_wallet(user,3000);p=c.preview_order(user)
    assert p["requires_high_value_confirmation"]
    with pytest.raises(HTTPException) as e:c.place_order(user,p["confirmation_id"],False)
    assert e.value.status_code==428 and not entries
    c.place_order(user,p["confirmation_id"],True)
    assert c.get_wallet(user)["balance"]==750
