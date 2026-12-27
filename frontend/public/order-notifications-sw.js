// Web Push only; do not cache pages, authentication, or orders.
const titles=Object.freeze({
  PLACED:'Order placed', ACCEPTED:'Order accepted', PREPARING:'Food is preparing',
  OUT_FOR_DELIVERY:'Order out for delivery', DELIVERED:'Order delivered', CANCELLED:'Order cancelled',
});
self.addEventListener('install',event=>event.waitUntil(self.skipWaiting()));
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
self.addEventListener('push',event=>{
  event.waitUntil((async()=>{
    let payload;
    try{payload=event.data?.json();}catch{return;}
    if(payload?.kind==='test'){
      await self.registration.showNotification('Twiggy Genie · Test notification',{
        body:'Mobile push is working on this device.',icon:'/icons/twiggy-192.png',tag:'twiggy-test',
      });
      return;
    }
    if(payload?.kind!=='order'||!Object.hasOwn(titles,payload.status)||!/^[a-f0-9]{16}$/.test(payload.order_tag||''))return;
    await self.registration.showNotification('Twiggy Genie · '+titles[payload.status],{
      body:'Simulated food order. Open Twiggy for details.',
      icon:'/icons/twiggy-192.png',badge:'/icons/twiggy-192.png',
      tag:'twiggy-'+payload.order_tag+'-'+payload.status,
    });
  })());
});
self.addEventListener('notificationclick',event=>{
  event.notification.close();
  event.waitUntil((async()=>{
    const url=new URL('/#orders',self.location.origin).href;
    const tabs=await self.clients.matchAll({type:'window',includeUncontrolled:true});
    for(const tab of tabs){
      if(new URL(tab.url).origin===self.location.origin){
        await tab.navigate(url);
        return tab.focus();
      }
    }
    return self.clients.openWindow(url);
  })());
});
