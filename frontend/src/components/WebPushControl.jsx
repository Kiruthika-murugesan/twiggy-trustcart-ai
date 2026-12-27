import {useEffect,useState} from 'react';
import {apiRequest} from '../api.js';

const swPath='/order-notifications-sw.js';
const supported=()=>Boolean(window.isSecureContext && window.Notification && navigator.serviceWorker && window.PushManager);
const worker=()=>navigator.serviceWorker.getRegistration('/');
async function request(path,options){
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),20000);
  try{return await apiRequest('/api/push/'+path,{...options,signal:controller.signal});}
  finally{clearTimeout(timer);}
}
const call=(token,path,body)=>request(path,{token,method:'POST',body:JSON.stringify(body)});
function keyBytes(value){
  const decoded=atob(value.replace(/-/g,'+').replace(/_/g,'/')+'='.repeat((4-value.length%4)%4));
  return Uint8Array.from(decoded,x=>x.charCodeAt(0));
}
async function registrationReady(){
  // Prefer the active registration and allow first install time. Bound the wait.
  let timer;
  try{return await Promise.race([navigator.serviceWorker.ready,new Promise((_,reject)=>{timer=setTimeout(()=>reject(new Error('Notification service is not ready. Reload and try again.')),15000);})]);}
  finally{clearTimeout(timer);}
}
async function removeSubscription(token,sub){
  if(!sub)return;
  let removed=false,local=false;
  try{await call(token,'unsubscribe',{endpoint:sub.endpoint});removed=true;}catch{}
  try{local=await sub.unsubscribe();}catch{}
  if(!removed&&!local)throw new Error('Could not disable notifications. Check your connection or block notifications in browser settings.');
}
export async function disableDevicePush(token){
  if(!supported())return;
  const reg=await worker();
  if(reg)await removeSubscription(token,await reg.pushManager.getSubscription());
}

export default function WebPushControl({token}){
  const [config,setConfig]=useState(null),[active,setActive]=useState(false),[busy,setBusy]=useState(false),[message,setMessage]=useState('');
  const available=supported();
  useEffect(()=>{
    if(!available)return;
    let gone=false;
    (async()=>{
      try{
        const cfg=await request('config',{token});
        if(gone)return;
        setConfig(cfg);
        const reg=await worker();
        const sub=await reg?.pushManager.getSubscription();
        if(sub && cfg.enabled){
          const state=await call(token,'status',{endpoint:sub.endpoint});
          if(!gone)setActive(Boolean(state.active && Notification.permission==='granted'));
        }
      }catch{if(!gone)setMessage('Could not check Web Push availability. Reload to try again.');}
    })();
    return()=>{gone=true;};
  },[token,available]);
  async function enable(){
    if(busy||!config?.enabled)return;
    setBusy(true);setMessage('');
    try{
      // This request begins directly in the click handler, never on sign-in.
      const permission=Notification.permission==='granted'?'granted':await Notification.requestPermission();
      if(permission!=='granted')throw new Error('Notifications were not allowed. Enable them in your browser or phone settings.');
      await navigator.serviceWorker.register(swPath,{scope:'/'});
      const reg=await registrationReady();
      let sub=await reg.pushManager.getSubscription();
      if(sub){
        const state=await call(token,'status',{endpoint:sub.endpoint});
        if(state.active){setActive(true);setMessage('Mobile push is already enabled on this device.');return;}
        await removeSubscription(token,sub);
      }
      sub=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:keyBytes(config.public_key)});
      try{
        const data=sub.toJSON();
        await call(token,'subscribe',{endpoint:sub.endpoint,keys:data.keys});
      }catch(err){
        // No orphaned locally active subscription after registration failure.
        await sub.unsubscribe().catch(()=>{});
        throw err;
      }
      setActive(true);setMessage('Mobile push enabled. Send a test notification to verify this device.');
    }catch(err){setMessage(err.message||'Could not enable Web Push.');}
    finally{setBusy(false);}
  }
  async function test(){
    if(busy)return;
    setBusy(true);setMessage('');
    try{
      const sub=await (await worker())?.pushManager.getSubscription();
      if(!sub){setActive(false);throw new Error('Enable mobile push again.');}
      const response=await call(token,'test',{endpoint:sub.endpoint});
      if(response.status==='submitted')setMessage('Test submitted to your browser push service. Check this device’s notifications.');
      else if(response.status==='expired'){await sub.unsubscribe().catch(()=>{});setActive(false);setMessage('Your subscription expired. Enable mobile push again.');}
      else setMessage('The push service did not accept the test. In-app notifications still work.');
    }catch(err){setMessage(err.message||'Could not send test notification.');}
    finally{setBusy(false);}
  }
  async function disable(){
    if(busy)return;
    setBusy(true);setMessage('');
    try{await disableDevicePush(token);setActive(false);setMessage('Mobile push disabled on this device.');}
    catch(err){setMessage(err.message);}
    finally{setBusy(false);}
  }
  return <div className="web-push-control">
    <div className="push-heading"><strong>Mobile push notifications</strong>{active&&<span className="sms-indicator sms-active">Enabled on this device</span>}</div>
    <p>Receive simulated order status updates on this device, even when Twiggy is closed, where supported. Enable on your phone to receive them there.</p>
    {!available?<small>Use a supported secure browser (Chrome on Android, or iPhone/iPad 16.4+ with Twiggy added to the Home Screen).</small>:
      config?.enabled===false?<small>Web Push is not yet configured on the server. In-app updates are available.</small>:
      config?.enabled?<div className="push-actions">
        {active?<><button type="button" className="secondary-button" onClick={test} disabled={busy}>Send test notification</button><button type="button" className="text-button" onClick={disable} disabled={busy}>Disable push</button></>:<button type="button" className="secondary-button device-alert-button" onClick={enable} disabled={busy}>{busy?'Please wait…':'Enable mobile push'}</button>}
      </div>:<small>Checking notification support…</small>}
    {message&&<small role="status">{message}</small>}
    {active&&<small>Signing out disables push on this browser. Closing the site does not.</small>}
  </div>;
}
