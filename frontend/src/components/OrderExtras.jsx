import {useState} from 'react';
import {apiRequest} from '../api.js';
import FoodImage from './FoodImage.jsx';
import WebPushControl from './WebPushControl.jsx';

const stages = [
  ['PLACED','Order placed','✓'], ['ACCEPTED','Accepted by restaurant','✓'],
  ['PREPARING','Food is preparing','♨'], ['OUT_FOR_DELIVERY','Out for delivery','↗'],
  ['DELIVERED','Order delivered','✓'], ['CANCELLED','Order cancelled','×'],
];
const byStatus=Object.fromEntries(stages.map(([id,label,icon])=>[id,{label,icon}]));
const when=value=>{const d=new Date(value);return value&&!Number.isNaN(d.getTime())?d.toLocaleString('en-IN'):'—'};
const stageEvents=orders=>orders.flatMap(order=>(order.timeline||[]).filter(e=>byStatus[e.status]).map(e=>({
  id:order.order_id+':'+e.status,order:order.order_id,restaurant:order.restaurant?.name||'Twiggy restaurant',
  status:e.status,at:e.at,sms:order.sms_status?.[e.status],requested:order.sms_requested,
}))).sort((a,b)=>Date.parse(b.at)-Date.parse(a.at));

function smsLabel(e,availability){
  if(e.sms==='submitted')return 'SMS submitted to provider';
  if(e.sms==='failed')return 'SMS failed · in-app available';
  if(e.sms==='not_sent')return 'SMS not sent · consent or number changed';
  if(e.sms==='daily_limit')return 'SMS daily limit reached';
  if(e.sms==='sending')return 'SMS attempt recorded · delivery unknown';
  if(e.requested&&availability==='ready')return 'SMS pending';
  return 'In-app';
}

export function OrderUpdates({orders,user,token,onRefresh}){
  const events=stageEvents(orders);
  const [readAt,setReadAt]=useState(0),[showAll,setShowAll]=useState(false);
  const availability=user?.sms_availability||'in_app_only';
  const unread=events.filter(e=>Date.parse(e.at)>readAt).length;
  return <section className="commerce-panel updates-panel" id="notifications">
    <div className="panel-title-row"><div><div className="panel-kicker">ORDER UPDATES</div><h3>Notifications {unread>0&&<span className="updates-count">{unread} new</span>}</h3></div><button className="text-button" onClick={onRefresh}>Refresh ↻</button></div>
    <div className="updates-settings"><span className={'sms-indicator '+(availability==='ready'?'sms-active':'')}>{availability==='ready'?'SMS enabled for new orders':availability==='not_authorized'?'SMS not authorized for this number':availability==='not_opted_in'?'SMS not opted in':'In-app notifications active'}</span>
      <p>{availability==='ready'?'Updates are submitted to the configured SMS provider. Handset delivery is not guaranteed.':'Enable SMS consent in Profile. Real SMS requires an authorized provider; in-app notifications do not.'}</p>
      <WebPushControl token={token}/>
    </div>
    {events.length===0?<p className="empty-state">Order updates appear here automatically as your food progresses through delivery.</p>:<>
      <div className="updates-toolbar"><span>Recent order activity</span><button className="text-button" onClick={()=>setReadAt(Date.now())}>Mark all read</button></div>
      <div className="updates-list" aria-label="Order notifications">{events.slice(0,showAll?30:5).map(e=><div className={'update-entry '+(Date.parse(e.at)>readAt?'update-unread':'')} key={e.id}>
        <span className={'update-icon '+(e.status==='CANCELLED'?'update-cancel':'')}>{byStatus[e.status].icon}</span>
        <div><strong>{byStatus[e.status].label}</strong><small>{e.restaurant} · #{e.order.slice(0,8)}</small><small>{smsLabel(e,availability)}</small></div><time>{when(e.at)}</time>
      </div>)}</div>
      {events.length>5&&<button className="text-button" onClick={()=>setShowAll(x=>!x)}>{showAll?'Show fewer':'Show more updates'}</button>}
    </>}
  </section>;
}

export function OrderTimeline({order}){
  const done=new Set((order.timeline||[]).map(e=>e.status));
  done.add(order.status);
  const shown=order.status==='CANCELLED'?stages.filter(x=>done.has(x[0])):stages.filter(x=>x[0]!=='CANCELLED');
  return <div className="order-timeline-mini" aria-label="Order lifecycle">{shown.map(([id,label,icon])=><span key={id} className={done.has(id)?'stage-done':'stage-waiting'}><i>{done.has(id)?icon:'○'}</i>{label}</span>)}</div>;
}

export function DishRating({order,item,token,onSaved}){
  const saved=order.dish_ratings?.find(r=>r.dish_id===item.dish_id);
  const [stars,setStars]=useState(0),[comment,setComment]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState(''),[local,setLocal]=useState(null);
  const submitted=saved||local;
  async function submit(event){
    event.preventDefault();
    if(!stars||busy)return;
    setBusy(true);setError('');
    try{
      const result=await apiRequest('/api/orders/'+encodeURIComponent(order.order_id)+'/ratings',{token,method:'POST',body:JSON.stringify({dish_id:item.dish_id,stars,comment})});
      setLocal(result);onSaved();
    }catch(err){setError(err.message);}
    finally{setBusy(false);}
  }
  return <div className="dish-review">
    <div className="review-dish"><FoodImage name={item.dish_name}/><span><strong>{item.dish_name}</strong><small>{submitted?'Your submitted rating':'Rate this delivered dish'}</small></span></div>
    {submitted?<div className="saved-review"><span className="rating-stars" aria-label={submitted.stars+' out of 5 stars'}>{'★'.repeat(submitted.stars)}{'☆'.repeat(5-submitted.stars)}</span><small>{submitted.stars}/5 · Rating saved</small>{submitted.comment&&<p>{submitted.comment}</p>}</div>:<form className="review-form" onSubmit={submit}>
      <div className="star-selector" role="group" aria-label={'Rate '+item.dish_name}>{[1,2,3,4,5].map(n=><button type="button" key={n} aria-label={n+' stars'} aria-pressed={stars===n} className={n<=stars?'selected':''} onClick={()=>setStars(n)}>{n<=stars?'★':'☆'}</button>)}</div>
      <label className="review-comment">Feedback (optional, private)<textarea value={comment} maxLength={400} rows={2} onChange={e=>setComment(e.target.value)} placeholder="How was your food?"/></label>
      {error&&<div className="alert error" role="alert">{error}</div>}
      <button className="secondary-button" disabled={!stars||busy} type="submit">{busy?'Saving…':'Submit rating'}</button>
    </form>}
  </div>;
}

export function downloadReceipt(order){
  const rupees=value=>'₹'+Number(value||0).toLocaleString('en-IN');
  const text=['TWIGGY GENIE — SIMULATED ORDER RECEIPT','Not a tax invoice or proof of payment.', '',
    'Order: '+order.order_id,'Restaurant: '+(order.restaurant?.name||'Twiggy'),
    'Created: '+when(order.created_at),'Status: '+order.status,'',
    ...((order.items||[]).map(i=>i.quantity+' × '+i.dish_name+' — '+rupees(i.line_total))),
    '', 'Subtotal: '+rupees(order.subtotal??order.total),'Delivery: '+rupees(order.delivery_fee),
    'Total: '+rupees(order.total),order.demo_wallet_charged?'Demo wallet used (no real money).':'Simulated order only.',
  ].join('\n');
  const url=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));
  const anchor=document.createElement('a');anchor.href=url;anchor.download='twiggy-'+order.order_id.slice(0,8)+'.txt';
  document.body.appendChild(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
