// Mocked production-bundle checks: npm run build;
// npm install --no-save --package-lock=false jsdom; node tests/wallet-ui-smoke.mjs
// Does not connect to the live backend or place any real or simulated hosted order.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {JSDOM} from 'jsdom';
const bundle=fs.readdirSync('dist/assets').find(x=>/^index-.*\.js$/.test(x));
assert.ok(bundle,'Run npm run build');
const source=fs.readFileSync('dist/assets/'+bundle,'utf8');
for(const key of ['hero','dosa','biryani','paneer','noodles','chaat','salad','fish','dessert','idli','vada','chicken','thali']){
  assert.ok(fs.statSync('dist/food/'+key+'.webp').size>1000,'Missing image '+key);
}
const user={id:'mock-user',email:'demo@example.com',profile:{full_name:'Mock user',city:'Chennai',diet:'veg',allergens:[],default_budget:500,address:'Demo'}};
const rest=[{id:'R066',name:'Dragon Hub 66',city:'Chennai',cuisine:'South Indian',rating:4.4,minimum_eta_minutes:27,lowest_dish_price:228,matching_dish_count:6},{id:'R012',name:'Desi House 12',city:'Chennai',cuisine:'Biryani',rating:4.2,minimum_eta_minutes:19,lowest_dish_price:272,matching_dish_count:4}];
const dish={id:'D1645',name:'Masala Dosa (Special)',veg_type:'veg',spice_level:3,prep_minutes:12,eta:{eta_minutes:27},allergens:[],price:228,eligible:true};
const item={dish_id:dish.id,dish_name:dish.name,quantity:1,unit_price:228,line_total:228};
const empty={items:[],total:0,item_count:0,delivery_fee:0,subtotal:0};
const basket={items:[item],restaurant:rest[0],total:228,subtotal:228,delivery_fee:0,item_count:1,within_default_budget:true,estimated_delivery_minutes:27};
const order={order_id:'mock-order-1',restaurant:rest[0],items:[item],status:'DELIVERED',total:228,timeline:[]};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(f,reason){for(let i=0;i<150;i++){if(f())return;await sleep(20)}throw new Error(reason)}
const dom=new JSDOM('<!doctype html><html><head></head><body><div id="root"></div></body></html>',{url:'http://localhost:5173',runScripts:'outside-only',pretendToBeVisual:true});
const w=dom.window,d=w.document,chat=[],errors=[];
let cart=basket,previewCalls=0,placeCalls=0,credit=0,spent=0;
w.sessionStorage.setItem('twiggy_token','mock-token');
w.TextDecoder=TextDecoder;w.HTMLElement.prototype.scrollIntoView=function(){};
w.addEventListener('error',e=>errors.push(e.message));
w.fetch=async(url,opts={})=>{
  const u=new URL(url),path=u.pathname.replace('/api/',''),method=opts.method||'GET';
  const reply=data=>new Response(JSON.stringify(data),{headers:{'content-type':'application/json'}});
  if(path==='genie/chat/stream'){
    assert.equal(opts.headers.Authorization,'Bearer mock-token');
    const message=JSON.parse(opts.body).message;chat.push(message);
    const answer=message==='Choose option 1'?{reply:'Review 1 × Masala Dosa · ₹228. No order placed.',confirmation:'standard',cart:basket,trace:[]}:message==='yes'?{reply:'Order placed successfully.',cart:empty,order,trace:[]}:{reply:'Here are matching options:',options:[{number:1,name:dish.name,restaurant:rest[0].name,total:228,eta:27}],trace:[]};
    return new Response('data: '+JSON.stringify({type:'done',answer})+'\n\n',{headers:{'content-type':'text/event-stream'}});
  }
  if(path==='wallet') return reply({enabled:credit>0,balance:credit-spent,credited:credit,spent});
  if(path==='wallet/top-up'){assert.equal(opts.headers.Authorization,'Bearer mock-token');credit+=JSON.parse(opts.body).amount;return reply({enabled:true,balance:credit-spent,credited:credit,spent});}
  if(path==='restaurants'){
    const cuisine=u.searchParams.get('cuisine');
    return reply({restaurants:rest.filter(x=>!cuisine||x.cuisine===cuisine)});
  }
  if(path.endsWith('/menu'))return reply({restaurant:rest[0],dishes:[dish],orderable:true});
  if(path==='cart/items'&&method==='POST'){cart=basket;return reply(cart)}
  if(path==='orders/preview'){assert.ok(credit-spent>=cart.total);previewCalls++;return reply({...basket,confirmation_id:'mock-confirm',expires_at:'2027-01-01T00:00:00Z',requires_high_value_confirmation:false})}
  if(path==='orders'&&method==='POST'){assert.equal(JSON.parse(opts.body).confirmation_id,'mock-confirm');placeCalls++;spent+=cart.total;cart=empty;return reply(order)}
  if(path==='cart'&&method==='DELETE'){cart=empty;return reply(cart)}
  return reply({'auth/me':user,health:{database:{connected:true}},'meta/dataset':{seeded:true,restaurants:120,dishes:3000,intents:40},cart,orders:{orders:[order]}}[path]??{});
};
const one=sel=>d.querySelector(sel),all=sel=>[...d.querySelectorAll(sel)];
const button=(sel,label)=>all(sel).find(b=>b.textContent.trim().includes(label));
try{
  w.eval(source);
  await until(()=>all('.restaurant-card').length===2,'Restaurant cards missing');
  await until(()=>one('.wallet-balance strong')?.textContent==='Not set','Wallet not loaded');
  async function fund(value){
    const input=one('#wallet-amount');
    Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype,'value').set.call(input,String(value));
    input.dispatchEvent(new w.Event('input',{bubbles:true}));
    await sleep(20);
    one('.wallet-form button').click();
  }
  await fund(200);
  await until(()=>one('.wallet-balance strong')?.textContent==='₹200','Initial demo balance not displayed');
  await until(()=>one('.cart-panel .wallet-insufficient'),'Insufficient warning missing');
  assert.ok(one('.cart-panel .wallet-insufficient').textContent.includes('₹28'));
  assert.equal(button('.cart-panel button','Preview order').disabled,true);
  assert.equal(previewCalls,0);
  await fund(100);
  await until(()=>one('.wallet-balance strong')?.textContent==='₹300','Top-up did not increase balance');
  await until(()=>!button('.cart-panel button','Preview order').disabled,'Affordable cart still blocked');
  button('.cart-panel button','Preview order').click();
  await until(()=>one('.preview-panel'),'Preview missing');
  assert.equal(placeCalls,0);
  assert.ok(one('.preview-panel .wallet-notice').textContent.includes('₹72'));
  button('.preview-panel button','Yes, place order').click();
  await until(()=>one('.wallet-balance strong')?.textContent==='₹72','Order balance not updated');
  assert.equal(placeCalls,1);
  assert.deepEqual(errors,[]);
  console.log('PASS: user-entered demo amount, over-balance warning, blocked preview, top-up, explicit confirmation, remaining balance');
}finally{dom.window.close()}
