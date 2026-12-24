"""Authenticated JSON and progressively streamed chat, sharing one controller."""
import asyncio
import json
import logging
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from backend.app.api.deps import get_current_user, bearer_scheme
from backend.app.services.genie import GenieError, Tools, LOCKS, state_for, mcp_connection, handle, USAGE

router=APIRouter(tags=["genie"])
logger=logging.getLogger("twiggy.genie")

class ChatRequest(BaseModel):
    message: str=Field(min_length=1,max_length=1200)
    chat_id: UUID

async def run_chat(body, user, credentials, emit=None):
    if credentials is None: raise HTTPException(401,"Authentication required")
    if not isinstance(user,dict): user=user.model_dump()
    uid=str(user.get("id") or user.get("user_id") or user.get("_id") or "")
    if not uid: raise HTTPException(401,"Authenticated user has no ID")
    profile=user.get("profile") or user
    if not isinstance(profile,dict): profile=profile.model_dump()
    key=uid+":"+str(body.chat_id)
    lock=LOCKS.setdefault(uid,asyncio.Lock())
    if lock.locked(): raise HTTPException(409,"Please wait for the previous Genie response.")
    async with lock:
        state=state_for(key)
        trace=[]
        usage={"model_calls":0,"input_tokens":0,"output_tokens":0,"thought_tokens":0,"missing_usage":0}
        context_token=USAGE.set(usage)
        try:
            async with mcp_connection(credentials.credentials) as session:
                tools=Tools(session,user,emit)
                trace=tools.trace
                try:
                    answer=await handle(tools,state,profile,body.message)
                except GenieError as exc:
                    state.pending=None; state.high_ack=False
                    answer={"reply":str(exc),"outcome":"rejected"}
        except asyncio.CancelledError:
            state.pending=None; state.high_ack=False
            raise
        except Exception as exc:
            logger.warning("Genie chat interrupted (%s)",type(exc).__name__)
            state.pending=None; state.high_ack=False
            answer={"reply":"Genie could not connect to the MCP server, or a tool response was interrupted. Check the backend logs and orders before retrying.","outcome":"error"}
        finally:
            USAGE.reset(context_token)
        if isinstance(answer.get("order"),dict): answer["order"].pop("user_id",None)
        return {**answer,"trace":trace,"usage":usage}

@router.post("/genie/chat")
async def chat(body: ChatRequest, user=Depends(get_current_user),
               credentials: HTTPAuthorizationCredentials=Depends(bearer_scheme)):
    return await run_chat(body,user,credentials)

def event(data):
    return "data: "+json.dumps(jsonable_encoder(data),ensure_ascii=False)+"\n\n"

@router.post("/genie/chat/stream")
async def chat_stream(body: ChatRequest, request: Request, user=Depends(get_current_user),
                      credentials: HTTPAuthorizationCredentials=Depends(bearer_scheme)):
    async def generate():
        queue=asyncio.Queue()
        async def run():
            try:
                answer=await run_chat(body,user,credentials,queue.put_nowait)
                # Deterministic, validated reply text, not hidden model reasoning.
                for line in answer.get("reply","").splitlines(keepends=True):
                    queue.put_nowait({"type":"delta","text":line})
                    await asyncio.sleep(0)
                queue.put_nowait({"type":"done","answer":answer})
            except HTTPException as exc:
                queue.put_nowait({"type":"error","message":str(exc.detail)})
            except Exception:
                queue.put_nowait({"type":"error","message":"Request failed. Check cart and orders before retrying."})
        task=asyncio.create_task(run())
        try:
            yield event({"type":"start"})
            while True:
                if await request.is_disconnected(): break
                try: item=await asyncio.wait_for(queue.get(),timeout=10)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                yield event(item)
                if item["type"] in {"done","error"}: break
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task,return_exceptions=True)
    return StreamingResponse(generate(),media_type="text/event-stream",
                             headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})
