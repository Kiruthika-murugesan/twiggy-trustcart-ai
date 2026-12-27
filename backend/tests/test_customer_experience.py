"""Offline regression tests for mobile registration, status SMS, ratings and reorder."""
from copy import deepcopy
from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi import HTTPException
from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError
import pytest

from backend.app.schemas.auth import ProfileInput, EvalTokenProfile
from backend.app.services import notifications as sms, commerce as c, feedback as f

NOW = datetime(2026, 12, 26, 6, 0, tzinfo=timezone.utc)
PHONE = "+919876543210"  # synthetic fixture; no external calls
UID = "test-owner"
ORDERID = "test-order-123"
USER = {"user_id": UID, "auth_type": "password", "profile": {
    "city": "Chennai", "diet": "veg", "allergens": [], "mobile_number": PHONE, "sms_opt_in": True,
}}
DISH = {"id":"D1","name":"Idli","restaurant_id":"R1","veg_type":"veg","jain_friendly":True,
        "allergens":[],"spice_level":0,"price":175,"prep_minutes":10}
RESTAURANT = {"id":"R1","name":"Demo","city":"Chennai","is_open":True,"lat":13.08,"lng":80.27}
ITEM = {"dish_id":"D1","restaurant_id":"R1","quantity":2, "unit_price":100,"line_total":200}


@pytest.mark.parametrize("value", ["9876543210", "+91 98765 43210", "91-98765-43210"])
def test_indian_phone_normalized(value):
    p=ProfileInput(full_name="Demo",city="Chennai",mobile_number=value,sms_opt_in=True)
    assert p.mobile_number==PHONE


@pytest.mark.parametrize("value", ["123", "5555555555", "+1 212 555 1234", "987654321a"])
def test_bad_phone_rejected(value):
    with pytest.raises(ValidationError):
        ProfileInput(full_name="Demo",city="Chennai",mobile_number=value)


def test_consent_requires_number_but_legacy_profile_and_eval_unchanged():
    with pytest.raises(ValidationError):
        ProfileInput(full_name="Demo",city="Chennai",sms_opt_in=True)
    assert ProfileInput(full_name="Demo",city="Chennai").mobile_number is None
    assert EvalTokenProfile(diet="veg",city="Chennai",budget=500).budget==500


@pytest.fixture
def configured_sms(monkeypatch):
    monkeypatch.setattr(sms.settings,"sms_enabled",True)
    monkeypatch.setattr(sms.settings,"twilio_account_sid","AC"+"0"*32)
    monkeypatch.setattr(sms.settings,"twilio_auth_token","mock-secret")
    monkeypatch.setattr(sms.settings,"twilio_from_number","+15555550100")
    monkeypatch.setattr(sms.settings,"sms_allowed_numbers",[PHONE])
    monkeypatch.setattr(sms.settings,"sms_daily_limit",20)


def test_default_disabled_and_no_recipient_leak(monkeypatch):
    monkeypatch.setattr(sms.settings,"sms_enabled",False)
    assert sms.order_sms_fields(USER)["sms_pending"] is False
    public=c.serialize_order({"order_id":ORDERID,"sms_recipient_key":"private","sms_pending":True,"sms_status":{}})
    assert "sms_recipient_key" not in public and "sms_pending" not in public


def test_only_consented_authorized_demo_number(configured_sms):
    assert sms.sms_availability(USER)=="ready"
    assert sms.order_sms_fields(USER)["sms_pending"] is True
    assert PHONE not in str(sms.order_sms_fields(USER))
    other=deepcopy(USER);other["profile"]["mobile_number"]="+919111111111"
    assert not sms.order_sms_fields(other)["sms_pending"]
    other=deepcopy(USER);other["profile"]["sms_opt_in"]=False
    assert not sms.order_sms_fields(other)["sms_pending"]
    assert not sms.order_sms_fields({**USER,"auth_type":"evaluation"})["sms_pending"]


@pytest.fixture
def sms_db(configured_sms,monkeypatch):
    order={"order_id":ORDERID,"user_id":UID,"status":"PLACED","created_at":NOW,
           "timeline":[{"status":"PLACED","at":NOW}],**sms.order_sms_fields(USER)}
    user=deepcopy(USER)
    db=MagicMock()
    cursor=MagicMock();cursor.sort.return_value.limit.side_effect=lambda n: iter([deepcopy(order)] if order["sms_pending"] else [])
    db.orders.find.return_value=cursor
    db.users.find_one.side_effect=lambda query,*a: deepcopy(user) if query["user_id"]==UID else None
    def update(query,change):
        assert query["user_id"]==UID and query["order_id"]==ORDERID
        for key,condition in query.items():
            if key.startswith("sms_status.") and condition=={"$exists":False}:
                if key.split(".")[1] in order["sms_status"]:return MagicMock(modified_count=0)
        for key,value in change["$set"].items():
            if key.startswith("sms_status."):order["sms_status"][key.split(".")[1]]=value
            else:order[key]=value
        return MagicMock(modified_count=1)
    db.orders.update_one.side_effect=update
    db.sms_daily_limits.update_one.return_value=MagicMock(modified_count=1)
    provider=MagicMock(return_value="submitted")
    monkeypatch.setattr(sms,"db",db);monkeypatch.setattr(sms,"submit_sms",provider)
    return db,order,user,provider


def test_each_lifecycle_stage_sent_once_even_after_repoll(sms_db):
    db,order,user,provider=sms_db
    for status in ["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]:
        if status!="PLACED":
            order["status"]=status
            order["timeline"].append({"status":status,"at":NOW})
        assert sms.process_sms_once(NOW)==1
        assert sms.process_sms_once(NOW)==0
    assert [args.args[2] for args in provider.call_args_list]==["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]
    assert not order["sms_pending"]
    assert set(order["sms_status"].values())=={"submitted"}


def test_opt_out_before_next_status_prevents_sending(sms_db):
    db,order,user,provider=sms_db
    assert sms.process_sms_once(NOW)==1
    user["profile"]["sms_opt_in"]=False
    order["status"]="PREPARING";order["timeline"].append({"status":"PREPARING","at":NOW})
    sms.process_sms_once(NOW)
    assert provider.call_count==1 and order["sms_status"]["PREPARING"]=="not_sent"


def test_daily_cap_and_failure_no_automatic_repeat(sms_db):
    db,order,user,provider=sms_db
    db.sms_daily_limits.update_one.side_effect=DuplicateKeyError("cap")
    sms.process_sms_once(NOW)
    assert order["sms_status"]["PLACED"]=="daily_limit" and provider.call_count==0
    db.sms_daily_limits.update_one.side_effect=None
    order["status"]="CANCELLED";order["timeline"].append({"status":"CANCELLED","at":NOW})
    provider.return_value="failed"
    sms.process_sms_once(NOW);sms.process_sms_once(NOW)
    assert provider.call_count==1 and order["sms_status"]["CANCELLED"]=="failed"


def test_provider_fields_are_fixed_and_acceptance_is_not_delivery(configured_sms,monkeypatch):
    response=MagicMock();response.json.return_value={"sid":"SMdemo","status":"queued"}
    post=MagicMock(return_value=response);monkeypatch.setattr(sms.httpx,"post",post)
    assert sms.submit_sms(PHONE,ORDERID,"DELIVERED")=="submitted"
    assert post.call_args.kwargs["data"]["To"]==PHONE
    assert "Order delivered" in post.call_args.kwargs["data"]["Body"]
    assert "mock-secret" not in post.call_args.kwargs["data"]["Body"]


@pytest.fixture
def review_db(monkeypatch):
    order={"order_id":ORDERID,"user_id":UID,"status":"DELIVERED","items":[deepcopy(ITEM)],"dish_ratings":[]}
    db=MagicMock()
    def read(query,*a):
        return deepcopy(order) if query["order_id"]==ORDERID and query["user_id"]==UID else None
    db.orders.find_one.side_effect=read
    def write(query,change):
        review=change["$push"]["dish_ratings"]
        assert query["user_id"]==UID and query["status"]=="DELIVERED"
        assert query["dish_ratings"]["$not"]["$elemMatch"]["dish_id"]==review["dish_id"]
        if any(r["dish_id"]==review["dish_id"] for r in order["dish_ratings"]):return MagicMock(modified_count=0)
        order["dish_ratings"].append(deepcopy(review))
        return MagicMock(modified_count=1)
    db.orders.update_one.side_effect=write
    monkeypatch.setattr(f,"db",db)
    return db,order


def test_rating_delivered_owner_and_one_rating_per_dish(review_db):
    db,order=review_db
    payload=f.DishRatingInput(dish_id="D1",stars=5,comment="Great!")
    assert f.rate_dish(USER,ORDERID,payload)["stars"]==5
    with pytest.raises(HTTPException) as err:f.rate_dish(USER,ORDERID,payload)
    assert err.value.status_code==409 and len(order["dish_ratings"])==1


@pytest.mark.parametrize("status",["PLACED","PREPARING","CANCELLED"])
def test_rating_before_delivery_or_after_cancel_rejected(review_db,status):
    db,order=review_db;order["status"]=status
    with pytest.raises(HTTPException) as err:f.rate_dish(USER,ORDERID,f.DishRatingInput(dish_id="D1",stars=4))
    assert err.value.status_code==409
    db.orders.update_one.assert_not_called()


def test_rating_other_user_and_unordered_dish_rejected(review_db):
    db,_=review_db
    with pytest.raises(HTTPException) as err:f.rate_dish({"user_id":"other"},ORDERID,f.DishRatingInput(dish_id="D1",stars=5))
    assert err.value.status_code==404
    with pytest.raises(HTTPException) as err:f.rate_dish(USER,ORDERID,f.DishRatingInput(dish_id="D2",stars=5))
    assert err.value.status_code==422
    db.orders.update_one.assert_not_called()


@pytest.mark.parametrize("stars",[0,6,True,4.2,"5"])
def test_rating_bounds(stars):
    with pytest.raises(ValidationError):f.DishRatingInput(dish_id="D1",stars=stars)


def test_public_aggregate_contains_only_demo_rating_numbers(review_db):
    db,_=review_db
    db.orders.aggregate.return_value=[{"_id":"D1","average":4.3333,"count":3}]
    assert f.customer_ratings("R1")=={"ratings":[{"dish_id":"D1","average":4.3,"count":3}]}
    assert db.orders.aggregate.call_args.args[0][0]["$match"]["status"]=="DELIVERED"


@pytest.fixture
def reorder_db(monkeypatch):
    db=MagicMock();order={"order_id":ORDERID,"status":"DELIVERED","items":[deepcopy(ITEM)]}
    db.users.find_one.side_effect=lambda query,*a:deepcopy(USER)
    db.orders.find_one.side_effect=lambda query,*a:deepcopy(order) if query["user_id"]==UID and query["order_id"]==ORDERID else None
    monkeypatch.setattr(c,"db",db)
    monkeypatch.setattr(c,"cart_items_for_user",lambda u:[])
    monkeypatch.setattr(c,"get_dish_or_404",lambda id:deepcopy(DISH))
    monkeypatch.setattr(c,"get_restaurant_or_404",lambda id:deepcopy(RESTAURANT))
    monkeypatch.setattr(c,"restaurant_is_open",lambda r:True)
    save=MagicMock();monkeypatch.setattr(c,"save_cart",save)
    return db,order,save


def test_reorder_uses_current_price_never_places(reorder_db):
    db,order,save=reorder_db
    cart=c.reorder_previous(USER,ORDERID)
    assert cart["total"]==350 and cart["items"][0]["unit_price"]==175
    save.assert_called_once()
    db.orders.insert_one.assert_not_called();db.confirmations.insert_one.assert_not_called()


def test_reorder_existing_cart_never_overwritten(reorder_db,monkeypatch):
    db,order,save=reorder_db
    monkeypatch.setattr(c,"cart_items_for_user",lambda u:[ITEM])
    with pytest.raises(HTTPException):c.reorder_previous(USER,ORDERID)
    save.assert_not_called()


def test_reorder_rechecks_current_allergens_and_closed_restaurant(reorder_db,monkeypatch):
    db,order,save=reorder_db
    monkeypatch.setattr(c,"get_dish_or_404",lambda id:{**DISH,"veg_type":"nonveg"})
    with pytest.raises(HTTPException):c.reorder_previous(USER,ORDERID)
    monkeypatch.setattr(c,"get_dish_or_404",lambda id:DISH)
    monkeypatch.setattr(c,"restaurant_is_open",lambda r:False)
    with pytest.raises(HTTPException):c.reorder_previous(USER,ORDERID)
    save.assert_not_called()


def test_reorder_not_delivered_rejected(reorder_db):
    db,order,save=reorder_db;order["status"]="CANCELLED"
    with pytest.raises(HTTPException):c.reorder_previous(USER,ORDERID)
    save.assert_not_called()
