import React,{useEffect,useRef,useState} from "react";
import "./genie.css";
import {apiRequest,streamRequest} from "../api.js";
import {useGenieVoice} from "./useGenieVoice.js";
import FoodImage from "./FoodImage.jsx";
import {useWallet,WalletNotice,exceedsBalance} from "./DemoWallet.jsx";

const examples=["Find vegetarian food under ₹300 within 30 minutes","Get me a mild Jain meal","My usual","Show my cart","300 rupees ke andar veg biryani dikhao"];
const stages=["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"];
export default function GenieChat({token,children}) {
  const {wallet,refreshWallet,revision}=useWallet();
  const [messages,setMessages]=useState([{role:"genie",reply:"Hi! I'm Twiggy Genie. Tell me what you're craving, your budget, and any dietary preferences."}]);
  const [input,setInput]=useState(""),[busy,setBusy]=useState(false),[refresh,setRefresh]=useState(0);
  const [liveTrace,setLiveTrace]=useState([]),[partial,setPartial]=useState(""),[cart,setCart]=useState(null);
  const [order,setOrder]=useState(null),[traceOpen,setTraceOpen]=useState(true),[notice,setNotice]=useState("");
  const voice=useGenieVoice(text=>setInput(old=>(old.trim()?old.trim()+" "+text:text).slice(0,1200)));
  const endRef=useRef(null),alive=useRef(true),inFlight=useRef(false),request=useRef(null),chatId=useRef(null);
  useEffect(()=>{if(revision>0)setMessages(old=>old.map(m=>m.confirmation?{...m,confirmation:undefined}:m));},[revision]);
  if(!chatId.current) chatId.current=globalThis.crypto.randomUUID();
  useEffect(()=>{alive.current=true;return()=>{alive.current=false;request.current?.abort();};},[]);
  useEffect(()=>{endRef.current?.scrollIntoView({behavior:"smooth",block:"nearest"});},[messages,busy,partial]);
  useEffect(()=>{
    let active=true;
    async function load(){try{const c=await apiRequest("/api/cart",{token});if(active)setCart(c);}catch{if(active)setCart(null);}}
    load(); const timer=setInterval(load,7000);
    return()=>{active=false;clearInterval(timer);};
  },[token,refresh]);
  useEffect(()=>{
    if(!order?.order_id || ["DELIVERED","CANCELLED"].includes(order.status))return;
    const controller=new AbortController();let live=true;
    streamRequest("/api/orders/"+encodeURIComponent(order.order_id)+"/events",{token,signal:controller.signal,onEvent:o=>{if(live)setOrder(old=>({...old,...o}));}})
      .catch(()=>{if(live&&!controller.signal.aborted)setNotice("Live tracking disconnected. Use Track my order to refresh.");});
    return()=>{live=false;controller.abort();};
  },[token,order?.order_id]);
  async function send(text){
    const clean=text.trim();if(!clean||inFlight.current)return;
    voice.stopListening();voice.stopSpeaking();
    inFlight.current=true;setBusy(true);setInput("");setPartial("");setLiveTrace([]);setNotice("");
    setMessages(old=>[...old,{role:"user",reply:clean}]); request.current=new AbortController();
    let answer=null;
    try{
      await streamRequest("/api/genie/chat/stream",{token,method:"POST",body:{message:clean,chat_id:chatId.current},signal:request.current.signal,onEvent:e=>{
        if(!alive.current)return;
        if(e.type==="tool")setLiveTrace(old=>{const next=[...old];next[e.index]=e.tool;return next;});
        if(e.type==="delta")setPartial(old=>old+e.text);
        if(e.type==="done")answer=e.answer;
        if(e.type==="error")throw new Error(e.message);
      }});
      if(!answer)throw new Error("Response interrupted. Check your cart and orders before retrying.");
      if(alive.current){
        setMessages(old=>[...old,{role:"genie",...answer}]);
        voice.speak(answer.reply);
        if(answer.cart)setCart(answer.cart);
        if(answer.order?.order_id)setOrder(answer.order);
        setRefresh(n=>n+1);
      }
    }catch(err){if(alive.current&&err.name!=="AbortError")setMessages(old=>[...old,{role:"genie",reply:err.message}]);}
    finally{inFlight.current=false;if(alive.current){setBusy(false);setPartial("");setLiveTrace([]);setRefresh(n=>n+1);refreshWallet();}}
  }
  const last=messages[messages.length-1],traces=[...messages.flatMap(x=>x.trace||[]),...liveTrace.filter(Boolean)];
  return <><section className="genie-shell" id="genie-chat" aria-label="Twiggy Genie AI">
    <div className="genie-top"><div className="genie-title"><div className="genie-avatar" aria-hidden="true">✦</div><div><h2>Meet your Genie</h2><p>Ask for a meal, set your budget, or reorder a favourite.</p></div></div><span className="genie-powered"><i/> Gemini · MCP</span></div>
    <div className="genie-layout"><div className="genie-main">
    <div className="genie-messages" role="log" aria-live="polite">
      {messages.map((m,i)=><div key={i} className={"genie-message "+m.role}>
        <span className="genie-author">{m.role==="user"?"You":"Genie"}</span><div>{m.reply}</div>
        {i===messages.length-1&&m.options?.length>0&&<div className="genie-option-grid">{m.options.map(o=><button className="genie-option-card" key={o.number} disabled={busy} onClick={()=>send("Choose option "+o.number)}><FoodImage name={o.name}/><div className="option-content"><strong>{o.name}</strong><small>{o.restaurant}</small><span>₹{o.total??o.price} · {o.eta} min{o.rating?" · ★ "+o.rating:""}</span><small className="option-choose">Choose option {o.number} →</small></div></button>)}</div>}
      </div>)}
      {busy&&<div className="genie-message genie"><span className="genie-author">Genie</span>{partial||"Checking your request…"}</div>}
      <div ref={endRef}/>
    </div>
    {last.confirmation&&!busy&&<div className="genie-confirm"><strong>{last.confirmation==="high_value"?"Confirm high-value order":"Review your order"}</strong><span>Review item, final total and delivery estimate above.</span><WalletNotice total={last.cart?.total??cart?.total}/><div><button disabled={exceedsBalance(wallet,last.cart?.total??cart?.total)} onClick={()=>send("yes")} className="genie-primary">{last.confirmation==="high_value"?"Yes, confirm high-value order":"Yes, place order"}</button><button onClick={()=>send("no")}>Not now</button></div></div>}
    {messages.length===1&&<div className="genie-examples">{examples.map(x=><button key={x} onClick={()=>send(x)} disabled={busy}>{x}</button>)}</div>}
    <div className="genie-voice-bar" aria-label="Voice and meal suggestions">
      <button type="button" className={voice.listening?"genie-listening":""} disabled={busy||!voice.recognitionAvailable} aria-pressed={voice.listening} onClick={voice.startListening}>{voice.listening?"Stop mic":"🎙 Speak"}</button>
      <button type="button" disabled={!voice.playbackAvailable} aria-pressed={voice.autoRead} onClick={voice.toggleAutoRead}>{voice.autoRead?"Read replies: on":"Read replies: off"}</button>
      {voice.playbackAvailable&&last.role==="genie"&&!busy&&<button type="button" onClick={()=>voice.speaking?voice.stopSpeaking():voice.speak(last.reply,true)}>{voice.speaking?"Stop audio":"Read last reply"}</button>}
      <button type="button" disabled={busy} onClick={()=>send("Suggest food for this time of day")}>Suggest food for now (IST)</button>{wallet?.enabled&&wallet.balance>0&&<button type="button" disabled={busy} onClick={()=>send("Find food under ₹"+wallet.balance)}>Find food within balance</button>}
    </div>
    <small className="genie-voice-note" role="status">{voice.notice||(!voice.recognitionAvailable?"Microphone input is not supported here; typing still works.":"English or Hinglish · Review voice transcripts before sending. Browser speech services may process audio.")}</small>
    <form className="genie-form" onSubmit={e=>{e.preventDefault();send(input);}}><input aria-label="Message Genie" placeholder="What are you craving?" value={input} onChange={e=>setInput(e.target.value)} maxLength={1200}/><button className="genie-primary" type="submit" disabled={busy||!input.trim()}>Send</button></form>
    <small className="genie-note">Gemini interprets your request. The backend checks food restrictions and requires confirmation. This is a simulated ordering system, not a real food-delivery service.</small>
    </div><aside className="genie-side">
      <section className="genie-panel"><h3>🛍 Your live cart</h3>{!cart?<small>Waiting for cart…</small>:!cart.items?.length?<div className="genie-empty-cart"><span aria-hidden="true">🛍</span><strong>Your cart is empty</strong><small>Choose a dish to get started.</small></div>:<><small>{cart.restaurant?.name}</small>{cart.items.map(x=><div className="genie-cart-row" key={x.dish_id}><div className="genie-cart-food"><FoodImage name={x.dish_name}/><span>{x.quantity} × {x.dish_name}</span></div><strong>₹{x.line_total}</strong></div>)}<div className="genie-cart-row genie-total"><span>Total</span><strong>₹{cart.total}</strong></div><small>Estimated delivery: {cart.estimated_delivery_minutes} min</small><WalletNotice total={cart.total}/><div className="genie-examples"><button disabled={busy||exceedsBalance(wallet,cart.total)} onClick={()=>send("preview my cart")}>Review cart</button><button disabled={busy} onClick={()=>send("swap for something less spicy")}>Less spicy</button></div></>}</section>
      {order&&<section className="genie-panel"><h3>Live order tracking</h3>{order.items?.length>0&&<div className="tracking-food"><FoodImage name={order.items[0].dish_name}/><span>{order.items.map(x=>x.quantity+" × "+x.dish_name).join(", ")}</span></div>}<strong>{order.status?.replaceAll("_"," ")}</strong><div className="genie-stages">{stages.map((x,i)=><div key={x} className={stages.indexOf(order.status)>=i?"complete":""}>{x.replaceAll("_"," ")}</div>)}</div><small>{notice||"Simulated order status"}</small><button disabled={busy} onClick={()=>send("track my order")}>Refresh status</button></section>}
      <section className="genie-trace"><button className="genie-trace-toggle" onClick={()=>setTraceOpen(x=>!x)} aria-expanded={traceOpen}>Tool activity <span>{traces.length} calls {traceOpen?"−":"+"}</span></button>
      {traceOpen&&<div className="genie-trace-items">{!traces.length?<p>No tools called yet.</p>:traces.slice(-35).map((t,i)=><div className="genie-trace-line" key={i}><code>{t.tool}{t.source==="commerce"?" (cart API)":""}</code><span className={"genie-"+t.status}>{t.status}</span></div>)}</div>}</section>
    </aside></div>
  </section>{children&&React.cloneElement(children,{key:refresh})}</>;
}
