import {createContext, useCallback, useContext, useEffect, useRef, useState} from 'react';
import {apiRequest} from '../api.js';

const WalletContext=createContext({wallet:null,refreshWallet:async()=>{},revision:0});
export const useWallet=()=>useContext(WalletContext);
export const rupees=n=>'₹'+Number(n??0).toLocaleString('en-IN');
export const exceedsBalance=(wallet,total)=>wallet?.enabled===true && Number(total)>wallet.balance;

export function WalletProvider({token,children}){
  const [wallet,setWallet]=useState(null),[error,setError]=useState(''),[revision,setRevision]=useState(0);
  const sequence=useRef(0);
  const refreshWallet=useCallback(async()=>{
    const current=++sequence.current;
    try {
      const result=await apiRequest('/api/wallet',{token});
      if(current===sequence.current){
        setWallet(result);setError('');
      }
    } catch(err){
      if(current===sequence.current)setError(err.message);
    }
  },[token]);
  useEffect(()=>{
    refreshWallet();
    const timer=setInterval(refreshWallet,15000);
    window.addEventListener('focus',refreshWallet);
    return()=>{++sequence.current;clearInterval(timer);window.removeEventListener('focus',refreshWallet);};
  },[refreshWallet]);
  async function addFunds(amount){
    const result=await apiRequest('/api/wallet/top-up',{token,method:'POST',body:JSON.stringify({amount})});
    ++sequence.current;setWallet(result);setError('');setRevision(v=>v+1);
    // A newer confirmed order from another client may already exist.
    refreshWallet();
    return result;
  }
  return <WalletContext.Provider value={{wallet,error,refreshWallet,addFunds,revision}}>{children}</WalletContext.Provider>;
}

export function WalletPanel(){
  const {wallet,error,addFunds,refreshWallet}=useWallet();
  const [amount,setAmount]=useState(''),[busy,setBusy]=useState(false),[notice,setNotice]=useState(''),[failure,setFailure]=useState('');
  const guard=useRef(false);
  async function submit(e){
    e.preventDefault();
    if(guard.current)return;
    const value=Number(amount);
    if(!Number.isInteger(value)||value<1||value>100000){setFailure('Enter a whole amount from ₹1 to ₹100,000.');return;}
    guard.current=true;setBusy(true);setFailure('');setNotice('');
    try {
      const result=await addFunds(value);
      setAmount('');setNotice(`Added ${rupees(value)} in demo funds. Available: ${rupees(result.balance)}. Request a fresh order preview.`);
    }catch(err){
      setFailure(err.message+' Refresh the balance before retrying.');
      refreshWallet();
    }finally{guard.current=false;setBusy(false);}
  }
  return <section className="demo-wallet" id="wallet" aria-label="Demo wallet">
    <div className="wallet-heading"><div className="wallet-icon" aria-hidden="true">₹</div><div><h2>My demo wallet</h2><p>{wallet?.enabled?'Available balance':'Set your own available amount'}</p></div></div>
    <div className="wallet-balance" aria-live="polite"><strong>{wallet?.enabled?rupees(wallet.balance):wallet?'Not set':'—'}</strong><span>{wallet?.enabled?`Spent ${rupees(wallet.spent)} · ${rupees(wallet.credited)} added`:'Optional simulated funds'}</span></div>
    <form className="wallet-form" onSubmit={submit}><label htmlFor="wallet-amount">{wallet?.enabled?'Add demo funds (₹)':'Initial demo amount (₹)'}</label><div><input id="wallet-amount" type="number" inputMode="numeric" min="1" max="100000" step="1" placeholder="e.g. 500" value={amount} onChange={e=>setAmount(e.target.value)} required/><button className="primary-button" disabled={busy||!wallet||!!error} type="submit">{busy?'Adding…':wallet?.enabled?'Add funds':'Set balance'}</button></div></form>
    <p className="wallet-disclaimer">Demo credits only, not real money. Once enabled, orders cannot exceed your balance. Cancelled eligible orders restore the credit.</p>
    {error&&<div role="alert" className="alert error">Wallet unavailable: {error} <button className="text-button" onClick={refreshWallet}>Retry</button></div>}
    {notice&&<div role="status" className="alert success">{notice}</div>}
    {failure&&<div role="alert" className="alert error">{failure}</div>}
  </section>;
}

export function WalletNotice({total}){
  const {wallet}=useWallet();
  if(!wallet?.enabled || total==null)return null;
  const shortfall=Number(total)-wallet.balance;
  return <div className={'wallet-notice '+(shortfall>0?'wallet-insufficient':'wallet-enough')} aria-live="polite">
    <div><span>Demo wallet</span><strong>{rupees(wallet.balance)}</strong></div>
    {shortfall>0?<><p><strong>Insufficient balance by {rupees(shortfall)}.</strong> Reduce the quantity, choose a cheaper dish or add demo funds.</p><a href="#wallet">Add demo funds →</a></>:<p>Balance after this order: <strong>{rupees(-shortfall)}</strong></p>}
  </div>;
}
