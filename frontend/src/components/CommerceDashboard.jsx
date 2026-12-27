import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiRequest } from '../api.js';
import FoodImage, {cuisines} from './FoodImage.jsx';
import {useWallet, WalletNotice, exceedsBalance} from './DemoWallet.jsx';
import {OrderUpdates, OrderTimeline, DishRating, downloadReceipt} from './OrderExtras.jsx';

const money = (value) => `₹${Number(value || 0).toLocaleString('en-IN')}`;

export default function CommerceDashboard({ token, user }) {
  const {wallet,refreshWallet,revision}=useWallet();
  const [restaurants, setRestaurants] = useState([]);
  const [cart, setCart] = useState(null);
  const [menu, setMenu] = useState(null);
  const [orders, setOrders] = useState([]);
  const [ordersLoaded,setOrdersLoaded]=useState(false);
  const [ratings,setRatings]=useState({});
  const [reviewOpen,setReviewOpen]=useState(null);
  const [preview, setPreview] = useState(null);
  const [filters, setFilters] = useState({ cuisine: '', max_price: '', min_rating: '', max_eta_minutes: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [highValueAcknowledged, setHighValueAcknowledged] = useState(false);

  const headers = useMemo(() => ({ token }), [token]);

  const refreshCart = useCallback(async () => {
    const result = await apiRequest('/api/cart', headers);
    setCart(result);
  }, [headers]);

  const refreshOrders = useCallback(async () => {
    const result = await apiRequest('/api/orders?limit=8', headers);
    setOrders(result.orders || []);
    setOrdersLoaded(true);
  }, [headers]);

  const searchRestaurants = useCallback(async () => {
    setBusy(true);
    setError('');
    try {
      const params = new URLSearchParams();
      params.set('city', user?.profile?.city || 'Chennai');
      params.set('open_only', 'true');
      Object.entries(filters).forEach(([key, value]) => {
        if (value !== '') params.set(key, value);
      });
      const result = await apiRequest(`/api/restaurants?${params.toString()}`, headers);
      setRestaurants(result.restaurants || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }, [filters, headers, user]);

  useEffect(() => {
    searchRestaurants();
    refreshCart().catch((err) => setError(err.message));
    refreshOrders().catch(() => {});
  }, [searchRestaurants, refreshCart, refreshOrders]);

  useEffect(() => {
    const timer = window.setInterval(() => refreshOrders().catch(() => {}), 6000);
    return () => window.clearInterval(timer);
  }, [refreshOrders]);

  useEffect(() => {
    if(menu) document.getElementById('restaurant-menu')?.scrollIntoView({behavior:'smooth',block:'start'});
  }, [menu]);

  useEffect(() => {setPreview(null);setHighValueAcknowledged(false);}, [revision]);

  function changeFilter(event) {
    setFilters((current) => ({ ...current, [event.target.name]: event.target.value }));
  }

  async function openMenu(restaurant) {
    setError('');
    setNotice('');
    try {
      const result = await apiRequest(`/api/restaurants/${restaurant.id}/menu`, headers);
      setMenu(result);
      setRatings({});
      // Separate endpoint; keep the official dataset rating and MCP untouched.
      try {
        const feedback=await apiRequest('/api/orders/customer-ratings?restaurant_id='+encodeURIComponent(restaurant.id),headers);
        setRatings(Object.fromEntries((feedback.ratings||[]).map(r=>[r.dish_id,r])));
      }catch{/* Ratings are optional; menu remains usable. */}
    } catch (err) {
      setError(err.message);
    }
  }

  async function clearCart() {
    setBusy(true); setError(''); setNotice(''); setPreview(null);
    try {
      const result = await apiRequest('/api/cart', { ...headers, method: 'DELETE' });
      setCart(result); setNotice('Cart cleared.');
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  async function addDish(dish) {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const result = await apiRequest('/api/cart/items', {
        ...headers, method: 'POST', body: JSON.stringify({ dish_id: dish.id, quantity: 1 }),
      });
      setCart(result);
      setPreview(null);
      setNotice(`${dish.name} added to your cart. Safety checks passed.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function updateQuantity(dishId, quantity) {
    try {
      const result = await apiRequest(`/api/cart/items/${dishId}`, {
        ...headers, method: 'PATCH', body: JSON.stringify({ quantity }),
      });
      setCart(result);
      setPreview(null);
    } catch (err) {
      setError(err.message);
    }
  }

  async function makePreview() {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const result = await apiRequest('/api/orders/preview', { ...headers, method: 'POST' });
      setPreview(result);
      setHighValueAcknowledged(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function confirmOrder() {
    if (!preview) return;
    if (exceedsBalance(wallet,preview.total)) {setError("Insufficient demo wallet balance. Reduce your cart or add demo funds.");return;}
    if (preview.requires_high_value_confirmation && !highValueAcknowledged) {
      setError('Please acknowledge the order total above ₹2,000 before placing it.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      const result = await apiRequest('/api/orders', {
        ...headers, method: 'POST',
        body: JSON.stringify({
          confirmation_id: preview.confirmation_id,
          high_value_confirmed: highValueAcknowledged,
        }),
      });
      setNotice(`Order placed successfully. Order ID: ${result.order_id}`);
      setPreview(null);
      await Promise.all([refreshCart(), refreshOrders(), refreshWallet()]);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function cancelOrder(orderId) {
    try {
      await apiRequest(`/api/orders/${orderId}/cancel`, { ...headers, method: 'POST' });
      setNotice('Order cancelled.');
      await Promise.all([refreshOrders(),refreshWallet()]);
    } catch (err) {
      setError(err.message);
    }
  }

  async function reorder(orderId){
    setBusy(true);setError('');setNotice('');
    try {
      const freshCart=await apiRequest('/api/orders/'+encodeURIComponent(orderId)+'/reorder',{...headers,method:'POST'});
      setCart(freshCart);setPreview(null);setHighValueAcknowledged(false);
      setNotice('Previous dishes added at current prices. Review and confirm before ordering.');
      document.getElementById('manual-cart')?.scrollIntoView({behavior:'smooth',block:'start'});
    }catch(err){setError(err.message);}
    finally{setBusy(false);}
  }

  return (
    <section className="commerce-shell" id="discover">
      <div className="commerce-heading">
        <div>
          <div className="eyebrow">EXPLORE THE MENU</div>
          <h2>Find your next favourite.</h2>
          <p>Find something delicious in your city. Browse by cuisine, price or delivery time.</p>
        </div>
        <div className="profile-chip"><span className="profile-chip-dot" />{user?.profile?.city} · {user?.profile?.diet}</div>
      </div>

      <div className="cuisine-picker" aria-label="Filter by cuisine">
        <button className={'cuisine-tile all-cuisines '+(!filters.cuisine?'active':'')} aria-pressed={!filters.cuisine} onClick={()=>setFilters(f=>({...f,cuisine:''}))}><span className="all-food-icon">✳</span><strong>All food</strong></button>
        {cuisines.map(([cuisine,kind])=><button className={'cuisine-tile '+(filters.cuisine===cuisine?'active':'')} key={cuisine} aria-pressed={filters.cuisine===cuisine} onClick={()=>setFilters(f=>({...f,cuisine}))}><FoodImage kind={kind}/><strong>{cuisine}</strong></button>)}
      </div>
      <p className="image-disclaimer">Food photos are representative AI-generated illustrations.</p>
      {error && <div className="alert error commerce-alert">{error}</div>}
      {notice && <div className="alert success commerce-alert" role="status">{notice} <a href="#manual-cart">View cart</a></div>}

      <div className="commerce-layout">
        <div className="commerce-main-column">
          {menu && (
            <section className="commerce-panel menu-panel" id="restaurant-menu">
              <div className="panel-title-row"><div><span className="panel-kicker">MENU</span><h3>{menu.restaurant.name}</h3><p>{menu.restaurant.cuisine} · {menu.restaurant.city}</p></div><button className="text-button" onClick={() => setMenu(null)}>Close ×</button></div>
              {!menu.orderable && <div className="alert error">This restaurant is currently closed. You can view the menu but cannot add dishes.</div>}
              <div className="dish-list">
                {menu.dishes.map((dish) => (
                  <article className="dish-row" key={dish.id}>
                    <div className="dish-image-wrap"><FoodImage name={dish.name} cuisine={menu.restaurant.cuisine}/><span className={'diet-dot '+(dish.veg_type==='veg'?'is-veg':'is-nonveg')} title={dish.veg_type} aria-label={dish.veg_type}/></div>
                    <div className="dish-info"><strong>{dish.name}</strong><span>{dish.spice_level}/5 spice · {dish.prep_minutes} min prep · ETA {dish.eta.eta_minutes} min</span>{dish.allergens?.length > 0 && <small>Allergens: {dish.allergens.join(', ')}</small>}{ratings[dish.id]&&<small className="customer-rating">★ {ratings[dish.id].average.toFixed(1)} · {ratings[dish.id].count} demo customer rating{ratings[dish.id].count===1?'':'s'}</small>}</div>
                    <div className="dish-action"><strong>{money(dish.price)}</strong><button disabled={!menu.orderable || busy || dish.eligible===false} onClick={() => addDish(dish)}>{dish.eligible===false?'Unavailable':'Add +'}</button></div>
                  </article>
                ))}
                {!menu.dishes.length && <div className="empty-state">No dishes in this menu match your profile.</div>}
              </div>
            </section>
          )}


          <section className="commerce-panel">
            <div className="panel-title-row"><div><h3>Restaurants for you</h3></div><span className="result-count">{restaurants.length} matches</span></div>
            <div className="filter-grid">
              <label>Cuisine<select name="cuisine" value={filters.cuisine} onChange={changeFilter}><option value="">All cuisines</option>{['South Indian','North Indian','Chinese','Street Food','Healthy','Seafood','Biryani','Desserts'].map((x) => <option key={x}>{x}</option>)}</select></label>
              <label>Max dish price<input name="max_price" type="number" min="0" placeholder="Any price" value={filters.max_price} onChange={changeFilter} /></label>
              <label>Minimum rating<input name="min_rating" type="number" min="0" max="5" step="0.1" placeholder="Any rating" value={filters.min_rating} onChange={changeFilter} /></label>
              <label>Max delivery ETA<input name="max_eta_minutes" type="number" min="1" max="240" placeholder="Any time" value={filters.max_eta_minutes} onChange={changeFilter} /></label>
            </div>
            <button className="primary-button search-button" disabled={busy} onClick={searchRestaurants}>{busy ? 'Searching…' : 'Apply filters'} <span>⌕</span></button>
            <div className="restaurant-grid">
              {restaurants.map((restaurant) => (
                <article className="restaurant-card" key={restaurant.id}>
                  <div className="restaurant-art"><FoodImage cuisine={restaurant.cuisine}/><span className="cuisine-badge">{restaurant.cuisine}</span></div>
                  <div className="restaurant-body"><h4>{restaurant.name}</h4><small className="restaurant-city">{restaurant.city}</small>
                  <div className="restaurant-meta"><span>★ {Number(restaurant.rating).toFixed(1)}</span><span>{restaurant.minimum_eta_minutes} min ETA</span></div>
                  <div className="restaurant-meta muted"><span>From {money(restaurant.lowest_dish_price)}</span><span>{restaurant.matching_dish_count} matching dishes</span></div>
                  <button className="secondary-button" onClick={() => openMenu(restaurant)}>View menu <span>→</span></button></div>
                </article>
              ))}
              {!restaurants.length && <div className="empty-state">No matching restaurants. Try relaxing one of your filters.</div>}
            </div>
          </section>

          <OrderUpdates orders={orders} loaded={ordersLoaded} user={user} token={token} onRefresh={()=>refreshOrders().catch(err=>setError(err.message))}/>
          <section className="commerce-panel orders-panel" id="orders">
            <div className="panel-title-row"><div><span className="panel-kicker">ORDER HISTORY</span><h3>Your recent orders</h3></div><button className="text-button" onClick={refreshOrders}>Refresh ↻</button></div>
            <div className="order-list">
              {orders.map((order) => (
                <article className="order-card" key={order.order_id}><div className="order-row">
                  <div className="order-summary"><FoodImage name={order.items?.[0]?.dish_name}/><div><strong>{order.restaurant?.name || 'Twiggy restaurant'}</strong><span>{order.items?.map(x=>x.quantity+' × '+x.dish_name).join(', ') || 'Order details'}</span><span className="order-amount">{money(order.total)} · {order.items?.length || 0} dish lines</span><small className="order-id">{order.order_id.slice(0, 8)}…</small></div></div>
                  <div className="order-right"><span className={`order-status status-${order.status.toLowerCase()}`}>{order.status.replaceAll('_', ' ')}</span>{['PLACED','ACCEPTED'].includes(order.status) && <button className="cancel-button" onClick={() => cancelOrder(order.order_id)}>Cancel</button>}</div>
                  </div>
                  <OrderTimeline order={order}/>
                  <div className="order-extras-actions">
                    <button className="text-button" type="button" onClick={()=>downloadReceipt(order)}>Download receipt ↓</button>
                    {order.status==='DELIVERED'&&<>
                      <button className="secondary-button" type="button" disabled={busy} onClick={()=>reorder(order.order_id)}>Order again ↻</button>
                      <button className="secondary-button rate-order-button" type="button" aria-expanded={reviewOpen===order.order_id} onClick={()=>setReviewOpen(s=>s===order.order_id?null:order.order_id)}>{reviewOpen===order.order_id?'Hide ratings':(order.dish_ratings?.length?'View / rate dishes':'Rate food ★')}</button>
                    </>}
                  </div>
                  {order.status==='DELIVERED'&&reviewOpen===order.order_id&&<div className="order-review-list">{(order.items||[]).map(item=><DishRating key={item.dish_id} order={order} item={item} token={token} onSaved={()=>refreshOrders().catch(()=>{})}/>)}</div>}
                </article>
              ))}
              {!orders.length && <div className="empty-state">Your placed orders will appear here. Status updates refresh automatically.</div>}
            </div>
          </section>
        </div>

        <aside className="commerce-side-column">
          <section className="commerce-panel cart-panel" id="manual-cart">
            <div className="panel-title-row"><div><span className="panel-kicker">YOUR BASKET</span><h3>Live cart</h3></div><span className="cart-count">{cart?.item_count || 0}</span></div>
            {cart?.restaurant && <div className="cart-restaurant">{cart.restaurant.name}</div>}
            <div className="cart-items">
              {(cart?.items || []).map((item) => (
                <div className="cart-item" key={item.dish_id}>
                  <div className="cart-item-food"><FoodImage name={item.dish_name}/><div><strong>{item.dish_name}</strong><small>{item.quantity} × {money(item.unit_price)}</small></div></div>
                  <div className="cart-item-right"><strong>{money(item.line_total)}</strong><div className="quantity-control"><button onClick={() => updateQuantity(item.dish_id, Math.max(0, item.quantity - 1))}>−</button><span>{item.quantity}</span><button onClick={() => updateQuantity(item.dish_id, item.quantity + 1)}>+</button></div></div>
                </div>
              ))}
              {!cart?.items?.length && <div className="empty-cart">Your cart is empty. Explore a restaurant menu to add a dish.</div>}
            </div>
            <button className="text-button" disabled={busy} onClick={clearCart}>Clear cart</button>
            <div className="cart-total-row"><span>Subtotal</span><strong>{money(cart?.subtotal)}</strong></div>
            <div className="cart-total-row"><span>Delivery fee</span><strong>{cart?.delivery_fee ? money(cart.delivery_fee) : "Free"}</strong></div>
            <div className="cart-grand-total"><span>Total</span><strong>{money(cart?.total)}</strong></div>
            <WalletNotice total={cart?.total}/>
            {cart?.items?.length > 0 && <>
              <div className={`budget-note ${cart.within_default_budget ? 'budget-ok' : 'budget-over'}`}>{cart.within_default_budget ? '✓ Within your default budget' : `Above your default budget (${money(cart.default_budget)})`}</div>
              <button className="primary-button full-button" disabled={busy || exceedsBalance(wallet,cart?.total)} onClick={makePreview}>Preview order <span>→</span></button>
            </>}
          </section>

          {preview && (
            <section className="commerce-panel preview-panel">
              <span className="panel-kicker">SAFETY REVIEW PASSED</span>
              <h3>Confirm your order</h3>
              <div className="safety-check"><span>✓</span> Dietary preference verified</div>
              <div className="safety-check"><span>✓</span> Allergens checked</div>
              <div className="safety-check"><span>✓</span> Restaurant availability checked</div>
              <div className="safety-check"><span>✓</span> Cart price recalculated</div>
              <div className="preview-total"><span>Order total</span><strong>{money(preview.total)}</strong></div>
              <WalletNotice total={preview.total}/>
              <p className="preview-eta">Estimated delivery: {preview.estimated_delivery_minutes} minutes</p>
              {preview.requires_high_value_confirmation && <label className="high-value-check"><input type="checkbox" checked={highValueAcknowledged} onChange={(e) => setHighValueAcknowledged(e.target.checked)} /> I explicitly approve this order above ₹2,000.</label>}
              <button className="primary-button full-button" disabled={busy || exceedsBalance(wallet,preview.total) || (preview.requires_high_value_confirmation && !highValueAcknowledged)} onClick={confirmOrder}>Yes, place order <span>✓</span></button>
              <button className="cancel-preview" onClick={() => setPreview(null)}>Not now</button>
              <small className="expiry-note">Confirmation expires at {new Date(preview.expires_at).toLocaleTimeString()}.</small>
            </section>
          )}
        </aside>
      </div>
    </section>
  );
}
