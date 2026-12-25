// Optional development test: npm run build; npm install --no-save --package-lock=false jsdom; node tests/bonus-ui-smoke.mjs
// Runs the production bundle with fake browser speech events and a mocked API.
// It never contacts Gemini, MongoDB, or a live order endpoint.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {JSDOM} from 'jsdom';
const bundle=fs.readdirSync('dist/assets').find(x=>/^index-.*\.js$/.test(x));
assert.ok(bundle,'Run npm run build first');
const script=fs.readFileSync('dist/assets/'+bundle,'utf8');
const spoken='300 rupees ke andar veg biryani dikhao';
const USER={id:'mock-user',email:'demo@example.com',profile:{full_name:'Mock user',city:'Chennai',diet:'veg',allergens:[],default_budget:500,address:'Demo'}};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(f,reason){for(let i=0;i<100;i++){if(f())return;await sleep(20)}throw new Error(reason)}
function makePage(withVoice=true){
  const dom=new JSDOM('<!doctype html><html><head></head><body><div id="root"></div></body></html>',{url:'http://localhost:5173',runScripts:'outside-only',pretendToBeVisual:true});
  const w=dom.window, sent=[], spokenReplies=[];
  w.sessionStorage.setItem('twiggy_token','mock-token');
  w.HTMLElement.prototype.scrollIntoView=function(){};
  w.TextDecoder=TextDecoder;
  Object.defineProperty(w,'isSecureContext',{value:true});
  Object.defineProperty(w,'SpeechRecognition',{value:withVoice?class{
    start(){setTimeout(()=>{if(!this.stopped){this.onresult?.({resultIndex:0,results:[Object.assign([{transcript:spoken}],{isFinal:true})]});this.onend?.()}},20)}
    abort(){this.stopped=true;this.onend?.()}
  }:undefined});
  Object.defineProperty(w,'speechSynthesis',{value:{speak(u){spokenReplies.push(u.text);setTimeout(()=>u.onend?.(),20)},cancel(){}}});
  Object.defineProperty(w,'SpeechSynthesisUtterance',{value:class{constructor(text){this.text=text}}});
  w.fetch=async(url,options={})=>{
    const path=new URL(url).pathname.replace('/api/','');
    if(path==='genie/chat/stream'){
      const message=JSON.parse(options.body).message;
      assert.equal(options.headers.Authorization,'Bearer mock-token');sent.push(message);
      const reply=message.includes('time of day')?'Suggested evening snack options (India time):':'Here are matching options: Veg Biryani.';
      return new Response('data: '+JSON.stringify({type:'done',answer:{reply,outcome:'options',options:[],trace:[]}})+'\n\n',{headers:{'content-type':'text/event-stream'}});
    }
    const data={'auth/me':USER,health:{status:'ok',database:{connected:true}},'meta/dataset':{seeded:true,restaurants:120,dishes:3000,intents:40},cart:{items:[],total:0,item_count:0},orders:{orders:[]},restaurants:{restaurants:[],count:0}}[path]??{};
    return new Response(JSON.stringify(data),{headers:{'content-type':'application/json'}});
  };
  w.eval(script);
  const panel=()=>w.document.querySelector('#genie-chat');
  const button=label=>[...panel()?.querySelectorAll('button')??[]].find(b=>b.textContent.trim()===label);
  const field=()=>panel()?.querySelector('input[aria-label="Message Genie"]');
  return {w,dom,sent,spokenReplies,panel,button,field};
}
const page=makePage();
try{
  await until(()=>page.button('🎙 Speak'),'Genie not rendered');
  page.button('🎙 Speak').click();
  await until(()=>page.field()?.value===spoken,'Transcript not inserted');
  assert.deepEqual(page.sent,[]); console.log('PASS: voice input populates editable field without sending');
  page.button('Read replies: off').click();await until(()=>page.button('Read replies: on'),'Read replies toggle did not update');
  page.button('Send').click();await until(()=>page.spokenReplies.length===1,'Spoken reply not generated');
  assert.deepEqual(page.sent,[spoken]); assert.equal(page.spokenReplies[0],'Here are matching options: Veg Biryani.');
  console.log('PASS: confirmed Send uses authenticated chat and speaks validated reply');
  await until(()=>page.button('Suggest food for now (IST)')&&!page.button('Suggest food for now (IST)').disabled,'Chat still busy');
  page.button('Suggest food for now (IST)').click();
  await until(()=>page.panel()?.textContent.includes('Suggested evening snack options (India time):'),'Missing time recommendation');
  assert.equal(page.sent.at(-1),'Suggest food for this time of day'); console.log('PASS: meal suggestion uses existing chat');
}finally{page.dom.window.close()}
const fallback=makePage(false);
try{
  await until(()=>fallback.button('🎙 Speak'),'Fallback UI not rendered');
  assert.equal(fallback.button('🎙 Speak').disabled,true);assert.equal(fallback.field().disabled,false);
  console.log('PASS: unsupported voice preserves typed input');
}finally{fallback.dom.window.close()}
