// Run npm run build; npm install --no-save --package-lock=false jsdom;
// node tests/customer-ui-smoke.mjs. All API responses are mocked.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {JSDOM} from 'jsdom';
const bundle=fs.readdirSync('dist/assets').find(x=>/^index-.*\.js$/.test(x));
assert.ok(bundle,'Build required');
const source=fs.readFileSync('dist/assets/'+bundle,'utf8');
const dom=new JSDOM('<!doctype html><html><body><div id="root"></div></body></html>',{url:'http://localhost:5173',runScripts:'outside-only',pretendToBeVisual:true});
const w=dom.window,d=w.document, errors=[];
w.TextDecoder=TextDecoder;w.HTMLElement.prototype.scrollIntoView=function(){};
w.addEventListener('error',e=>errors.push(e.message));
const restaurant={id:'R066',name:'Dragon Hub 66',city:'Chennai',cuisine:'South Indian',rating:4.4,minimum_eta_minutes:27,lowest_dish_price:228,matching_dish_count:6};
const dish={id:'D1645',name:'Masala Dosa',veg_type:'veg',spice_level:3,prep_minutes:12,eta:{eta_minutes:27},allergens:[],price:228,eligible:true};
const item={dish_id:dish.id,dish_name:dish.name,quantity:1,unit_price:228,line_total:228};
const empty={items:[],total:0,item_count:0,subtotal:0,delivery_fee:0};
const basket={items:[item],restaurant,total:228,subtotal:228,delivery_fee:0,item_count:1,within_default_budget:true,estimated_delivery_minutes:27};
const event=(status)=>({status,at:new Date().toISOString()});
let user=null,signup=null,cart=empty,rateCalls=0,reorderCalls=0,placeCalls=0,receipt=null,filename='';
let order={order_id:'mock-order-1',restaurant,items:[item],status:'PREPARING',total:228,subtotal:228,delivery_fee:0,timeline:[event('PLACED'),event('ACCEPTED'),event('PREPARING')]};
w.Blob=Blob;
w.URL.createObjectURL=blob=>{receipt=blob;return 'blob:demo-receipt';};
w.URL.revokeObjectURL=()=>{};
w.HTMLAnchorElement.prototype.click=function(){filename=this.download;};
w.fetch=async(url,opts={})=>{
  const u=new URL(url),p=u.pathname.replace('/api/',''),method=opts.method||'GET';
  const json=data=>new Response(JSON.stringify(data),{headers:{'content-type':'application/json'}});
  if(p==='auth/signup'){
    signup=JSON.parse(opts.body);assert.equal(signup.profile.mobile_number,'9876543210');
    assert.equal(signup.profile.sms_opt_in,true);
    user={user_id:'demo-id',email:signup.email,profile:{...signup.profile,mobile_number:'+919876543210'},sms_availability:'in_app_only'};
    return json({access_token:'fake-token'});
  }
  if(p==='auth/me')return json(user);
  if(p==='health')return json({database:{connected:true}});
  if(p==='meta/dataset')return json({seeded:true,restaurants:120,dishes:3000,intents:40});
  if(p==='wallet')return json({enabled:false,balance:0,spent:0,credited:0});
  if(p==='restaurants')return json({restaurants:[restaurant]});
  if(p.endsWith('/menu'))return json({restaurant,dishes:[dish],orderable:true});
  if(p==='orders/customer-ratings')return json({ratings:[{dish_id:dish.id,average:4.5,count:2}]});
  if(p==='cart')return json(cart);
  if(p==='orders'&&method==='GET')return json({orders:[order]});
  if(p==='orders'&&method==='POST'){placeCalls++;return json(order);}
  if(p==='orders/mock-order-1/ratings'){
    assert.equal(order.status,'DELIVERED');assert.equal(opts.headers.Authorization,'Bearer fake-token');
    const data=JSON.parse(opts.body);assert.equal(data.dish_id,dish.id);assert.equal(data.stars,5);
    rateCalls++;order={...order,dish_ratings:[data]};return json(data);
  }
  if(p==='orders/mock-order-1/reorder'){assert.equal(opts.headers.Authorization,'Bearer fake-token');reorderCalls++;cart=basket;return json(cart);}
  return json({});
};
const one=s=>d.querySelector(s),all=s=>[...d.querySelectorAll(s)];
const button=(sel,label)=>all(sel).find(b=>b.textContent.trim().includes(label));
const wait=ms=>new Promise(r=>setTimeout(r,ms));
async function until(f,reason){for(let i=0;i<200;i++){if(f())return;await wait(15)}throw new Error(reason)}
function input(name,value){
  const el=one('input[name="'+name+'"]');Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype,'value').set.call(el,value);el.dispatchEvent(new w.Event('input',{bubbles:true}));
}
try{
  w.eval(source);
  await until(()=>one('input[name="mobile_number"]'),'Mobile registration missing');
  assert.equal(one('input[name="mobile_number"]').required,true);
  input('full_name','Demo');input('email','demo@example.com');input('password','testpass123');input('mobile_number','9876543210');
  one('input[name="sms_opt_in"]').click();
  await wait(30);button('.auth-form button','Create my account').click();
  await until(()=>one('#notifications')&&one('.order-status'),'Authenticated order screen missing');
  assert.ok(signup);
  assert.ok(one('#notifications').textContent.includes('Food is preparing'));
  assert.ok(one('#notifications').textContent.includes('In-app notifications active'));
  assert.equal(one('.rate-order-button'),null);
  order={...order,status:'DELIVERED',timeline:[...order.timeline,event('OUT_FOR_DELIVERY'),event('DELIVERED')]};
  button('#notifications button','Refresh').click();
  await until(()=>one('.rate-order-button'),'Delivered rating button missing');
  assert.ok(one('#notifications').textContent.includes('Order delivered'));
  assert.ok(one('#notifications').textContent.includes('Out for delivery'));
  one('.rate-order-button').click();
  await until(()=>one('.star-selector'),'Rating form missing');
  assert.equal(button('.review-form button','Submit rating').disabled,true);
  one('.star-selector button[aria-label="5 stars"]').click();
  await until(()=>!button('.review-form button','Submit rating').disabled,'Rating selection did not enable submit');
  button('.review-form button','Submit rating').click();
  await until(()=>one('.saved-review'),'Saved rating missing');
  assert.equal(rateCalls,1);
  button('.order-extras-actions button','Download receipt').click();
  assert.ok(filename.endsWith('.txt'));assert.ok((await receipt.text()).includes('SIMULATED ORDER RECEIPT'));
  button('.order-extras-actions button','Order again').click();
  await until(()=>one('.cart-item-food'),'Reorder did not populate cart');
  assert.equal(reorderCalls,1);assert.equal(placeCalls,0);
  assert.ok(button('.cart-panel button','Preview order'));
  one('.restaurant-card button').click();
  await until(()=>one('.customer-rating'),'Customer rating aggregate missing');
  assert.ok(one('.customer-rating').textContent.includes('4.5'));
  assert.deepEqual(errors,[]);
  console.log('PASS: mobile registration, consent, status events, delivered-only ratings, aggregate ratings, receipt, reorder without checkout');
}finally{dom.window.close()}
