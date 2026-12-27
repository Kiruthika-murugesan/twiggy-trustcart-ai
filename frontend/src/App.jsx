import { useEffect, useMemo, useState } from 'react';
import { apiRequest } from './api.js';
import {disableDevicePush} from './components/WebPushControl.jsx';
import CommerceDashboard from './components/CommerceDashboard.jsx';
import GenieChat from './components/GenieChat.jsx';
import FoodImage from './components/FoodImage.jsx';
import {WalletProvider, WalletPanel} from './components/DemoWallet.jsx';

const CITIES = ['Bengaluru', 'Chennai', 'Delhi', 'Hyderabad', 'Mumbai', 'Pune'];
const DIETS = [
  { value: 'veg', label: 'Vegetarian' },
  { value: 'nonveg', label: 'Non-vegetarian' },
  { value: 'jain', label: 'Jain' },
  { value: 'eggetarian', label: 'Eggetarian' },
];

function App() {
  const [mode, setMode] = useState('signup');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [token, setToken] = useState(() => sessionStorage.getItem('twiggy_token') || '');
  const [user, setUser] = useState(null);
  const [health, setHealth] = useState(null);
  const [dataset, setDataset] = useState(null);
  const [editProfile, setEditProfile] = useState(false);
  const [showProfile, setShowProfile] = useState(false);
  const [profileVersion, setProfileVersion] = useState(0);
  const [form, setForm] = useState({
    full_name: '', email: '', password: '', address: '', city: 'Chennai',
    diet: 'veg', allergens: '', default_budget: '500', mobile_number: '', sms_opt_in: false,
  });

  const dbConnected = health?.database?.connected === true;
  const seeded = dataset?.seeded === true;

  const profileRows = useMemo(() => {
    if (!user?.profile) return [];
    const p = user.profile;
    return [
      ['City', p.city || 'Not set'],
      ['Diet', DIETS.find((x) => x.value === p.diet)?.label || p.diet || 'Not set'],
      ['Allergens', p.allergens?.length ? p.allergens.join(', ') : 'None recorded'],
      ['Default budget', `₹${Number(p.default_budget ?? 500).toLocaleString('en-IN')}`],
      ['Address', p.address || 'Add later'],
      ['Mobile', p.mobile_number ? '+91 ••••••'+p.mobile_number.slice(-4) : 'Not set'],
      ['SMS updates', user.sms_availability === 'ready' ? 'Enabled for new orders' : 'In-app updates available'],
    ];
  }, [user]);

  async function refreshSystem() {
    try {
      const [h, d] = await Promise.all([
        apiRequest('/api/health'),
        apiRequest('/api/meta/dataset'),
      ]);
      setHealth(h);
      setDataset(d);
    } catch (err) {
      setHealth({ status: 'offline', database: { connected: false, error: err.message } });
      setDataset(null);
    }
  }

  async function loadUser(currentToken) {
    const current = await apiRequest('/api/auth/me', { token: currentToken });
    setUser(current);
  }

  useEffect(() => {
    refreshSystem();
  }, []);

  useEffect(() => {
    if (!token) return;
    loadUser(token).catch(() => {
      sessionStorage.removeItem('twiggy_token');
      setToken('');
      setUser(null);
    });
  }, [token]);

  function updateField(event) {
    const { name, value, type, checked } = event.target;
    setForm((previous) => ({ ...previous, [name]: type === "checkbox" ? checked : value }));
  }

  async function submitAuth(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    setNotice('');
    try {
      if (mode === 'signup') {
        const payload = {
          email: form.email,
          password: form.password,
          profile: {
            full_name: form.full_name,
            address: form.address,
            city: form.city,
            diet: form.diet,
            allergens: form.allergens.split(',').map((x) => x.trim()).filter(Boolean),
            default_budget: Number(form.default_budget),
            mobile_number: form.mobile_number,
            sms_opt_in: form.sms_opt_in,
          },
        };
        const result = await apiRequest('/api/auth/signup', {
          method: 'POST', body: JSON.stringify(payload),
        });
        sessionStorage.setItem('twiggy_token', result.access_token);
        setToken(result.access_token);
        setNotice('Your account is ready. Welcome to TrustCart.');
      } else {
        const result = await apiRequest('/api/auth/login', {
          method: 'POST',
          body: JSON.stringify({ email: form.email, password: form.password }),
        });
        sessionStorage.setItem('twiggy_token', result.access_token);
        setToken(result.access_token);
        setNotice('You are signed in.');
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function beginEdit() {
    const p = user.profile;
    setForm({ ...form, ...p, allergens: (p.allergens || []).join(', '), password: '', mobile_number: p.mobile_number || '', sms_opt_in: !!p.sms_opt_in });
    setEditProfile(true);
    setError('');
    setNotice('');
  }

  async function saveProfile(event) {
    event.preventDefault();
    setBusy(true); setError(''); setNotice('');
    try {
      const profile = {
        full_name: form.full_name, address: form.address, city: form.city,
        diet: form.diet, allergens: form.allergens.split(',').map(x => x.trim()).filter(Boolean),
        default_budget: Number(form.default_budget),
        latitude: null, longitude: null,
        mobile_number: form.mobile_number || null,
        sms_opt_in: !!form.mobile_number && form.sms_opt_in,
      };
      const current = await apiRequest('/api/profile', {token, method:'PUT', body:JSON.stringify(profile)});
      setUser(current); setEditProfile(false); setProfileVersion(v => v + 1);
      setNotice('Profile saved. Any pending order review has been invalidated. Clear incompatible items from your cart.');
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  async function signOut() {
    let pushWarning=false;
    try { await disableDevicePush(token); } catch { pushWarning=true; }
    setEditProfile(false);
    setShowProfile(false);
    setForm({full_name:"",email:"",password:"",address:"",city:"Chennai",diet:"veg",allergens:"",default_budget:"500",mobile_number:"",sms_opt_in:false});
    sessionStorage.removeItem('twiggy_token');
    setToken('');
    setUser(null);
    setNotice(pushWarning?'Signed out. Push could not be disabled: block notifications in your browser settings.':'You have signed out.');
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <a className="brand" href="#home" aria-label="Twiggy TrustCart home">
          <span className="brand-mark" aria-hidden="true">✳</span>
          <span>Twiggy<span className="brand-light">Genie</span></span>
        </a>
        {user && <nav className="main-nav" aria-label="Main navigation"><a href="#genie-chat">✦ Ask Genie</a><a href="#discover">Discover</a><a href="#manual-cart">Cart</a><a href="#wallet">Wallet</a><a href="#notifications">Updates</a><a href="#orders">Orders</a></nav>}
        <div className="topbar-right">
          {user ? <><span className="location-chip">⌖ {user.profile?.city}</span><button className="profile-button" onClick={()=>setShowProfile(x=>!x)} aria-expanded={showProfile} aria-controls="food-profile"><span className="avatar">{(user.profile?.full_name||'U').charAt(0).toUpperCase()}</span><span>Profile</span></button><button className="text-button signout-button" onClick={signOut}>Sign out</button></> : <span className={'status-pill '+(dbConnected ? 'online' : 'offline')}><i /> {dbConnected ? 'Service online' : 'Connecting to service'}</span>}
        </div>
      </header>

      <section className={'hero-grid '+(user ? 'signed-in' : 'signed-out')+(user && showProfile?' profile-open':'')} id="home">
        <div className="hero-copy">
          <div className="hero-text">
            <div className="eyebrow"><span className="sparkle">✦</span> YOUR AI FOOD COMPANION</div>
            <h1>{user ? <>Hungry, {(user.profile?.full_name||'foodie').split(' ')[0]}?<br/><span>Let’s find your favourite.</span></> : <>Good food,<br/><span>made for you.</span></>}</h1>
            <p className="hero-description">{user ? 'Tell Genie what you crave. Find food that fits your preferences, budget and delivery time.' : 'Discover delicious food and order with confidence. Your AI Genie checks your preferences, budget and listed allergens before you confirm.'}</p>
            <div className="feature-pills"><span>✓ Diet-aware</span><span>✓ Allergy checks</span><span>✓ Budget-aware</span></div>
            {user && <div className="hero-actions"><a className="primary-button" href="#genie-chat">✦ Ask Genie <span>↗</span></a><a className="hero-secondary" href="#discover">Explore menus →</a></div>}
          </div>
          <div className="hero-food">
            <FoodImage kind="hero" eager className="hero-photo"/>
            <div className="hero-photo-tag"><span className="photo-star">✦</span><div><strong>Something for every craving</strong><small>Explore 3,000 dishes across 6 cities</small></div></div>
          </div>
          {!user && <div className="stats-row">
            <div><strong>{dataset?.restaurants ?? '—'}</strong><small>Restaurants</small></div>
            <div><strong>{dataset?.dishes?.toLocaleString('en-IN') ?? '—'}</strong><small>Dishes</small></div>
            <div><strong>6</strong><small>Cities</small></div>
          </div>}
        </div>
        {(!user || showProfile) && <section className="auth-card" id="food-profile">
          {!user ? (
            <>
              <div className="card-heading">
                <div className="card-icon">✦</div>
                <div><div className="card-kicker">WELCOME TO TWIGGY</div><h2>{mode === 'signup' ? 'Create your account' : 'Welcome back'}</h2></div>
              </div>
              <div className="mode-switch" role="tablist" aria-label="Authentication mode">
                <button className={mode === 'signup' ? 'selected' : ''} onClick={() => { setMode('signup'); setError(''); }}>Sign up</button>
                <button className={mode === 'login' ? 'selected' : ''} onClick={() => { setMode('login'); setError(''); }}>Log in</button>
              </div>
              <form onSubmit={submitAuth} className="auth-form">
                {mode === 'signup' && <label>Full name<input name="full_name" value={form.full_name} onChange={updateField} placeholder="Your name" required maxLength="100" /></label>}
                <label>Email address<input type="email" name="email" value={form.email} onChange={updateField} placeholder="you@example.com" autoComplete="email" required /></label>
                <label>Password<input type="password" name="password" value={form.password} onChange={updateField} placeholder="At least 8 characters" minLength="8" autoComplete={mode === 'signup' ? 'new-password' : 'current-password'} required /></label>
                {mode === 'signup' && (
                  <>
                    <label>Mobile number <span className="optional">(India)</span><input name="mobile_number" type="tel" autoComplete="tel" placeholder="10-digit mobile number" inputMode="tel" maxLength="30" value={form.mobile_number} onChange={updateField} required /></label>
                    <label className="sms-consent"><input name="sms_opt_in" type="checkbox" checked={form.sms_opt_in} onChange={updateField}/><span>Send simulated order updates to my mobile by SMS when available.</span></label>
                    <div className="form-two-col">
                      <label>City<select name="city" value={form.city} onChange={updateField}>{CITIES.map((city) => <option key={city}>{city}</option>)}</select></label>
                      <label>Food preference<select name="diet" value={form.diet} onChange={updateField}>{DIETS.map((diet) => <option key={diet.value} value={diet.value}>{diet.label}</option>)}</select></label>
                    </div>
                    <label>Allergens <span className="optional">(comma separated)</span><input name="allergens" value={form.allergens} onChange={updateField} placeholder="e.g. peanut, dairy" /></label>
                    <div className="form-two-col">
                      <label>Default budget (₹)<input type="number" name="default_budget" value={form.default_budget} onChange={updateField} min="0" max="100000" required /></label>
                      <label>Delivery address <span className="optional">(optional)</span><input name="address" value={form.address} onChange={updateField} placeholder="Area, street" /></label>
                    </div>
                  </>
                )}
                {error && <div className="alert error">{error}</div>}
                {notice && <div className="alert success">{notice}</div>}
                <button className="primary-button" disabled={busy} type="submit">{busy ? 'Please wait…' : mode === 'signup' ? 'Create my account' : 'Log in'} <span>↗</span></button>
              </form>
              <p className="privacy-note">Your password is securely hashed. Your mobile number is private; SMS is optional and depends on the configured provider.</p>
            </>
          ) : (
            <div className="profile-view">
              <div className="card-heading">
                <div className="card-icon">✓</div>
                <div><div className="card-kicker">YOUR FOOD PROFILE</div><h2>Hello, {user.profile?.full_name || 'there'}.</h2></div>
              </div>
              <p className="profile-email">{user.email}</p>
              <div className="profile-list">{profileRows.map(([label, value]) => <div className="profile-row" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
              {editProfile ? <form className="auth-form" onSubmit={saveProfile}>
                <label>Full name<input name="full_name" value={form.full_name} onChange={updateField} required maxLength="100"/></label>
                <label>Mobile number<input name="mobile_number" type="tel" autoComplete="tel" placeholder="+91 or 10-digit number" maxLength="30" value={form.mobile_number} onChange={updateField}/></label>
                <label className="sms-consent"><input name="sms_opt_in" type="checkbox" checked={form.sms_opt_in} onChange={updateField}/><span>Receive simulated order-status SMS when available.</span></label>
                <label>Delivery address<input name="address" value={form.address} onChange={updateField} maxLength="300"/></label>
                <div className="form-two-col">
                  <label>City<select name="city" value={form.city} onChange={updateField}>{CITIES.map(city => <option key={city}>{city}</option>)}</select></label>
                  <label>Diet<select name="diet" value={form.diet} onChange={updateField}>{DIETS.map(diet => <option key={diet.value} value={diet.value}>{diet.label}</option>)}</select></label>
                </div>
                <label>Allergens (comma separated)<input name="allergens" value={form.allergens} onChange={updateField}/></label>
                <label>Default budget (₹)<input type="number" name="default_budget" value={form.default_budget} onChange={updateField} min="0" max="100000" required/></label>
                <button className="primary-button" type="submit" disabled={busy}>Save preferences</button>
                <button className="text-button" type="button" onClick={() => setEditProfile(false)}>Cancel</button>
              </form> : <button className="text-button" onClick={beginEdit}>Edit food profile</button>}
              
              {notice && <div className="alert success">{notice}</div>}
              {error && <div className="alert error">{error}</div>}
              <button className="primary-button" onClick={()=>setShowProfile(false)}>Done <span>✓</span></button>
              <button className="text-button" onClick={refreshSystem}>Refresh system status ↻</button>
            </div>
          )}
        </section>}
      </section>

      {user && <WalletProvider key={token} token={token}><WalletPanel/><GenieChat key={token + profileVersion} token={token}><CommerceDashboard token={token} user={user} /></GenieChat></WalletProvider>}

      <details className="system-strip">
        <summary>Service &amp; dataset status <span>{dbConnected && seeded ? "✓ Connected" : "Check status"}</span></summary>

        <div className="system-items">
          <div className="system-item"><span className={`check ${dbConnected ? 'good' : ''}`}>{dbConnected ? '✓' : '!'}</span><div><strong>MongoDB</strong><small>{dbConnected ? 'Connected' : 'Waiting for database'}</small></div></div>
          <div className="system-item"><span className={`check ${seeded ? 'good' : ''}`}>{seeded ? '✓' : '○'}</span><div><strong>Official dataset</strong><small>{seeded ? '120 restaurants · 3,000 dishes · 40 intents' : 'Run the dataset seed command'}</small></div></div>
          <div className="system-item"><span className="check good">✓</span><div><strong>API foundation</strong><small>FastAPI · JWT · profile endpoints</small></div></div>
        </div>
      </details>
      <footer><span><strong>Twiggy Genie</strong> · Simulated ordering only</span><span>Food images are AI-generated illustrations, not actual menu photos. · India AI Open</span></footer>
    </main>
  );
}

export default App;
