"""Offline Web Push contracts, secure submission, ownership and durable dispatch."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pydantic import SecretStr, ValidationError
from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from backend.app.services import web_push as p, commerce as c

NOW = datetime(2026,12,26,9,0,tzinfo=timezone.utc)
USER = {"user_id":"owner", "auth_type":"password"}
OTHER = {"user_id":"another", "auth_type":"password"}
ENDPOINT = "https://fcm.googleapis.com/fcm/send/synthetic-test"
BROWSER_KEY = ec.generate_private_key(ec.SECP256R1())
BROWSER_PUBLIC = p.b64(BROWSER_KEY.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))
AUTH = p.b64(b"0123456789abcdef")


@pytest.fixture
def enabled(monkeypatch):
    key = ec.generate_private_key(ec.SECP256R1())
    private = p.b64(key.private_bytes(serialization.Encoding.DER,serialization.PrivateFormat.TraditionalOpenSSL,serialization.NoEncryption()))
    monkeypatch.setattr(p.settings,"web_push_enabled",True)
    monkeypatch.setattr(p.settings,"web_push_private_key",SecretStr(private))
    monkeypatch.setattr(p.settings,"web_push_subject","https://twiggy-trustcart-ai.vercel.app")
    monkeypatch.setattr(p.settings,"web_push_daily_limit",300)
    assert p.configured()
    return key


@pytest.mark.parametrize("endpoint", [
    "http://fcm.googleapis.com/fcm/send/id", "https://127.0.0.1/a",
    "https://169.254.169.254/latest", "https://fcm.googleapis.com.evil.com/fcm/send/id",
    "https://fcm.googleapis.com@evil.com/fcm/send/id", "https://evil.com@fcm.googleapis.com/fcm/send/id",
    "https://fcm.googleapis.com:8443/fcm/send/id", "https://fcm.googleapis.com/other",
    "https://fcm.googleapis.com/fcm/send/id#fragment", "https://fcm.googleapis.com/fcm/send/\nid",
    "https://fcm.googleapis.com\\@evil.com/fcm/send/id",
])
def test_reject_arbitrary_endpoints(endpoint):
    with pytest.raises(ValidationError):
        p.EndpointInput(endpoint=endpoint)


@pytest.mark.parametrize("endpoint", [ENDPOINT,"https://fcm.googleapis.com/wp/id",
    "https://updates.push.services.mozilla.com/wpush/v2/id","https://web.push.apple.com/QHabc",
    "https://abc.notify.windows.com/token?x=1"])
def test_supported_provider_endpoints(endpoint):
    assert p.EndpointInput(endpoint=endpoint).endpoint==endpoint


@pytest.mark.parametrize("keys", [
    {"p256dh":"A"*87,"auth":AUTH},
    {"p256dh":BROWSER_PUBLIC,"auth":"bad"},
    {"p256dh":BROWSER_PUBLIC,"auth":"?"*22},
])
def test_invalid_keys(keys):
    with pytest.raises(ValidationError):
        p.SubscriptionInput(endpoint=ENDPOINT,keys=keys)


def test_order_flags_and_secret_not_serialized(enabled,monkeypatch):
    assert p.order_push_fields(USER)=={"push_pending":True}
    assert p.order_push_fields({**USER,"auth_type":"evaluation"})=={"push_pending":False}
    assert "push_pending" not in c.serialize_order({"order_id":"x","push_pending":True})
    monkeypatch.setattr(p.settings,"web_push_enabled",False)
    assert not p.order_push_fields(USER)["push_pending"]


def test_public_key_correct_and_generated_key_works(enabled, monkeypatch):
    import requests
    sent=[]
    def fake_send(session,request,**kwargs):
        assert kwargs.get("allow_redirects") is False
        assert request.url==ENDPOINT
        assert request.headers["content-encoding"]=="aes128gcm"
        sent.append(request)
        response=requests.Response();response.status_code=201;response._content=b"";response.request=request
        return response
    # Use the actual pywebpush SDK (signing + encrypted body), intercept HTTP.
    monkeypatch.setattr(requests.Session,"send",fake_send)
    sub={"endpoint":ENDPOINT,"keys":{"p256dh":BROWSER_PUBLIC,"auth":AUTH}}
    expected=p.b64(enabled.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint))
    assert p.public_key()==expected
    assert p.submit_push(sub,{"kind":"test"})=="submitted"
    assert len(sent)==1
    assert b'"kind"' not in sent[0].body
    assert expected in sent[0].headers["authorization"]
    assert sent[0].headers["ttl"]=="3600"


def test_provider_errors_and_redirect_not_followed(enabled,monkeypatch):
    import requests
    sub={"endpoint":ENDPOINT,"keys":{"p256dh":BROWSER_PUBLIC,"auth":AUTH}}
    for code,outcome in [(302,"failed"),(404,"expired"),(410,"expired"),(429,"failed"),(503,"failed")]:
        def fake_send(session,request,**kwargs):
            assert kwargs.get("allow_redirects") is False
            response=requests.Response(); response.status_code=code; response._content=b"";response.request=request
            response.headers["Location"]="https://127.0.0.1/never"
            return response
        monkeypatch.setattr(requests.Session,"send",fake_send)
        assert p.submit_push(sub,{"kind":"test"})==outcome


def test_owner_bound_subscriptions(enabled,monkeypatch):
    data=p.SubscriptionInput(endpoint=ENDPOINT,keys={"p256dh":BROWSER_PUBLIC,"auth":AUTH})
    db=MagicMock();monkeypatch.setattr(p,"db",db)
    collection=db.web_push_subscriptions;collection.find_one.return_value=None;collection.count_documents.return_value=0
    assert p.subscribe(USER,data,NOW)=={"active":True}
    stored=collection.insert_one.call_args.args[0]
    assert stored["user_id"]==USER["user_id"]
    assert stored["created_at"]==NOW
    collection.find_one.return_value=stored
    assert p.subscribe(USER,data,NOW)=={"active":True}
    assert collection.insert_one.call_count==1
    with pytest.raises(HTTPException) as conflict:
        p.subscribe(OTHER,data,NOW)
    assert conflict.value.status_code==409
    assert p.active_subscription(USER,ENDPOINT)==stored
    assert collection.find_one.call_args.args[0]["user_id"]==USER["user_id"]
    p.unsubscribe(OTHER,ENDPOINT)
    assert collection.delete_one.call_args.args[0]["user_id"]==OTHER["user_id"]
    with pytest.raises(HTTPException) as denied:
        p.subscribe({**USER,"auth_type":"evaluation"},data,NOW)
    assert denied.value.status_code==403


def test_max_devices_and_test_rate_limit(enabled,monkeypatch):
    db=MagicMock();monkeypatch.setattr(p,"db",db)
    sub=db.web_push_subscriptions
    sub.find_one.return_value=None;sub.count_documents.return_value=3
    data=p.SubscriptionInput(endpoint=ENDPOINT,keys={"p256dh":BROWSER_PUBLIC,"auth":AUTH})
    with pytest.raises(HTTPException) as cap:p.subscribe(USER,data,NOW)
    assert cap.value.status_code==409
    sub.find_one.return_value={"_id":"id","generation":"gen"}
    sub.update_one.return_value=MagicMock(modified_count=0)
    with pytest.raises(HTTPException) as limit:p.test_notification(USER,ENDPOINT,NOW)
    assert limit.value.status_code==429
    sender=MagicMock(return_value="submitted")
    monkeypatch.setattr(p,"submit_push",sender)
    monkeypatch.setattr(p,"reserve_attempt",lambda *_: True)
    sub.update_one.return_value=MagicMock(modified_count=1)
    assert p.test_notification(USER,ENDPOINT,NOW)=={"status":"submitted"}
    assert sender.call_args.args[1]=={"kind":"test"}


def test_durable_lifecycle_per_device(enabled,monkeypatch):
    db=MagicMock();monkeypatch.setattr(p,"db",db)
    order={"order_id":"order-1","user_id":"owner","created_at":NOW,"status":"PREPARING",
           "timeline":[{"status":s,"at":NOW} for s in ("PLACED","ACCEPTED","PREPARING")]}
    subs=[{"_id":"device"+str(i),"generation":"gen"+str(i),"user_id":"owner","created_at":NOW-timedelta(minutes=1)}
          for i in range(2)]
    db.users.find_one.return_value=USER
    db.orders.find.return_value.sort.return_value.limit.side_effect=lambda _:iter([deepcopy(order)])
    db.web_push_subscriptions.find.return_value.limit.side_effect=lambda _: iter(subs)
    db.web_push_subscriptions.find_one.return_value=subs[0]
    attempts=set()
    def claim(doc):
        if doc["_id"] in attempts:raise DuplicateKeyError("already claimed")
        attempts.add(doc["_id"])
    db.web_push_attempts.insert_one.side_effect=claim
    monkeypatch.setattr(p,"reserve_attempt",lambda *_: True)
    sender=MagicMock(return_value="submitted");monkeypatch.setattr(p,"submit_push",sender)
    assert p.process_push_once(NOW)==6
    assert p.process_push_once(NOW)==0
    assert sender.call_count==6
    query=db.web_push_subscriptions.find.call_args.args[0]
    assert query["user_id"]=="owner" and query["created_at"]=={"$lte":NOW}
    for call in sender.call_args_list:
        assert set(call.args[1])=={"kind","status","order_tag"}
    order["timeline"] += [{"status":"OUT_FOR_DELIVERY","at":NOW},{"status":"DELIVERED","at":NOW}]
    order["status"]="DELIVERED"
    assert p.process_push_once(NOW)==4
    assert p.process_push_once(NOW)==0
    assert sender.call_count==10
    assert db.orders.update_one.call_args.args[1]=={"$set":{"push_pending":False}}


def test_revoked_or_expired_device(enabled,monkeypatch):
    db=MagicMock();monkeypatch.setattr(p,"db",db)
    order={"order_id":"ord","user_id":"owner","created_at":NOW,"status":"DELIVERED",
           "timeline":[{"status":"DELIVERED","at":NOW}]}
    sub={"_id":"device","generation":"gen"}
    db.orders.find.return_value.sort.return_value.limit.return_value=[order]
    db.users.find_one.return_value=USER
    db.web_push_subscriptions.find.return_value.limit.return_value=[sub]
    db.web_push_subscriptions.find_one.return_value=None
    sender=MagicMock(return_value="expired");monkeypatch.setattr(p,"submit_push",sender)
    monkeypatch.setattr(p,"reserve_attempt",lambda *_: True)
    assert p.process_push_once(NOW)==1
    sender.assert_not_called()
    db.web_push_subscriptions.find_one.return_value=sub
    p.process_push_once(NOW)
    db.web_push_subscriptions.delete_one.assert_called_once_with({"_id":"device","generation":"gen"})
