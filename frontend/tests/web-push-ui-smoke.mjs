// Offline UI and service-worker checks. No browser permission or provider contact.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {JSDOM} from 'jsdom';
const bundle=fs.readdirSync('dist/assets').find(x=>/^index-.*\.js$/.test(x));
assert.ok(bundle,'Build required');
const source=fs.readFileSync('dist/assets/'+bundle,'utf8');
const dom=new JSDOM('<!doctype html><html><body><div id="root"></div></body></html>',{url:'https://twiggy.example.test',runScripts:'outside-only',pretendToBeVisual:true});
const w=dom.window,d=w.document,errors=[];
w.TextDecoder=TextDecoder;w.AbortSignal=AbortSignal;
w.HTMLElement.prototype.scrollIntoView=function(){};
w.addEventListener('error',e=>errors.push(e.message));
Object.defineProperty(w,'isSecureContext',{value:true});
let permissions=0,subscriptions=0,tests=0,unsubscribes=0,registered=0,active=false,sub=null;
const endpoint='https://fcm.googleapis.com/fcm/send/mock-device';
const keys={p256dh:'mock-p256dh',auth:'mock-auth'};
w.PushManager=function(){};
w.Notification={permission:'default',requestPermission:async()=>{permissions++;w.Notification.permission='granted';return 'granted';}};
const reg={pushManager:{
  getSubscription:async()=>sub,
  subscribe:async(options)=>{
    assert.equal(options.userVisibleOnly,true);assert.equal(options.applicationServerKey.length,65);
    subscriptions++;
    sub={endpoint,toJSON:()=>({endpoint,keys}),unsubscribe:async()=>{sub=null;return true;}};
    return sub;
  },
}};
Object.defineProperty(w.navigator,'serviceWorker',{value:{
  getRegistration:async()=>reg,register:async(path,opts)=>{assert.equal(path,'/order-notifications-sw.js');assert.equal(opts.scope,'/');registered++;return reg;},ready:Promise.resolve(reg),
}});
w.sessionStorage.setItem('twiggy_token','fake-token');
const user={user_id:'demo-id',email:'demo@example.com',profile:{full_name:'Demo',city:'Chennai',diet:'veg',allergens:[],default_budget:500}};
const key=new Uint8Array(65);key[0]=4;
const empty={items:[],total:0,item_count:0,subtotal:0,delivery_fee:0};
w.fetch=async(url,opts={})=>{
  const p=new URL(url).pathname.replace('/api/',''),json=data=>new Response(JSON.stringify(data),{headers:{'content-type':'application/json'}});
  if(p==='auth/me')return json(user);
  if(p==='health')return json({database:{connected:true}});
  if(p==='meta/dataset')return json({seeded:true,restaurants:120,dishes:3000,intents:40});
  if(p==='wallet')return json({enabled:false,balance:0,spent:0,credited:0});
  if(p==='restaurants')return json({restaurants:[]});
  if(p==='cart')return json(empty);
  if(p==='orders')return json({orders:[]});
  if(p==='push/config'){assert.equal(opts.headers.Authorization,'Bearer fake-token');return json({enabled:true,public_key:Buffer.from(key).toString('base64url')});}
  if(p.startsWith('push/')){
    assert.equal(opts.headers.Authorization,'Bearer fake-token');
    const data=JSON.parse(opts.body);assert.equal(data.endpoint,endpoint);
    if(p==='push/status')return json({active});
    if(p==='push/subscribe'){assert.deepEqual(data.keys,keys);active=true;return json({active});}
    if(p==='push/test'){tests++;assert.ok(active);return json({status:'submitted'});}
    if(p==='push/unsubscribe'){unsubscribes++;active=false;return json({active});}
  }
  return json({});
};
const button=s=>[...d.querySelectorAll('button')].find(b=>b.textContent.trim()===s);
const wait=ms=>new Promise(r=>setTimeout(r,ms));
async function until(f,reason){for(let i=0;i<200;i++){if(f())return;await wait(15)}throw new Error(reason)}
try{
  w.eval(source);
  await until(()=>button('Enable mobile push'),'Missing push opt-in');
  assert.equal(permissions,0);assert.equal(subscriptions,0);
  button('Enable mobile push').click();
  await until(()=>button('Send test notification'),'Subscription did not enable');
  assert.equal(permissions,1);assert.equal(subscriptions,1);assert.equal(registered,1);
  button('Send test notification').click();
  await until(()=>d.querySelector('.web-push-control').textContent.includes('Test submitted'),'Test result missing');
  assert.equal(tests,1);
  button('Disable push').click();
  await until(()=>button('Enable mobile push'),'Disable did not reset state');
  assert.equal(unsubscribes,1);assert.equal(sub,null);assert.equal(active,false);
  button('Enable mobile push').click();
  await until(()=>button('Send test notification'),'Re-enable failed');
  button('Sign out').click();
  await until(()=>!d.querySelector('.web-push-control'),'Sign out failed');
  assert.equal(unsubscribes,2);assert.equal(sub,null);assert.deepEqual(errors,[]);
}finally{dom.window.close();}
const handlers={},notifications=[];
const self={
  addEventListener:(event,fn)=>{handlers[event]=fn;},
  registration:{showNotification:async(title,options)=>notifications.push({title,options})},
  location:{origin:'https://twiggy.example.test'},
  clients:{matchAll:async()=>[],openWindow:async url=>url},
};
vm.runInNewContext(fs.readFileSync('public/order-notifications-sw.js','utf8'),{self,URL});
async function push(data){let pending;handlers.push({data:{json:()=>data},waitUntil:p=>{pending=p;}});await pending;}
await push({kind:'test'});
for(const status of ['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED','CANCELLED']){
  await push({kind:'order',status,order_tag:'0123456789abcdef'});
}
assert.equal(notifications.length,7);
assert.ok(notifications.at(-1).title.includes('cancelled'));
assert.equal(new Set(notifications.map(n=>n.options.tag)).size,7);
await push({kind:'order',status:'constructor',order_tag:'0123456789abcdef'});
assert.equal(notifications.length,7);
let pending,closed=false;
handlers.notificationclick({notification:{close:()=>{closed=true;}},waitUntil:p=>{pending=p;}});
assert.equal(await pending,'https://twiggy.example.test/#orders');assert.ok(closed);
console.log('PASS: opt-in, test, disable, sign-out cleanup; service worker handles all six order stages and test without an open page.');
