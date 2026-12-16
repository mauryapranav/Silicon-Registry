'use client';

import Link from 'next/link';
import {useEffect,useState,type FormEvent} from 'react';
import {api,request,session,errorMessage} from '@/lib/browser';

type Proposal = {id:number; kind:string; label:string; status:string; catalog_id:number|null; reason:string;
  possible_matches?:{id:number;label:string}[]};

export default function CatalogProposals() {
  const [auth,setAuth]=useState<boolean|null>(null);
  const [items,setItems]=useState<Proposal[]>([]);
  const [matches,setMatches]=useState<{id:number;label:string}[]>([]);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  useEffect(()=>{
    let active=true;
    session().then(async value=>{
      if (!active) return;
      setAuth(value.authenticated);
      if (value.authenticated) {
        const rows=await request<Proposal[]>(api+'catalog/proposals/');
        if (active) setItems(rows);
      }
    }).catch(cause=>{if(active)setError(errorMessage(cause));});
    return ()=>{active=false;};
  },[]);
  async function propose(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);setError('');
    const values=Object.fromEntries(new FormData(event.currentTarget));
    try {
      const proposal=await request<Proposal>(api+'catalog/proposals/','POST',values);
      setItems(current=>[proposal,...current.filter(item=>item.id!==proposal.id)]);
      setMatches(proposal.possible_matches || []);
    } catch(cause){setError(errorMessage(cause));}
    finally{setBusy(false);}
  }
  return <><section className="intro"><h1>Suggest missing hardware</h1>
    <p>Give reviewers the exact manufacturer, model or chip, and any identifying details. A reviewer will match it to the catalog.</p>
    <Link href="/contribute">Return to contribution</Link></section>
    {auth===false && <Link href="/login">Sign in to submit a proposal</Link>}
    {auth && <><form className="editor" onSubmit={propose}>
      <label>Type<select name="kind"><option value="machine">Computer</option><option value="component">Component</option></select></label>
      <label>Hardware name<input name="label" required maxLength={200}/></label>
      <label>Identifying details<textarea name="source_notes" maxLength={2000}/></label>
      <button disabled={busy}>Send proposal</button>
    </form>
    {matches.length>0 && <p role="status">Possible existing matches: {matches.map(match=>match.label).join(', ')}.</p>}
    <h2>Your proposals</h2><ul className="rows">{items.map(item=><li key={item.id}>
      <div><strong>{item.label}</strong><p>{item.status}{item.reason && ' - '+item.reason}</p></div>
      {item.catalog_id && <Link href={'/contribute?'+new URLSearchParams({kind:item.kind,id:String(item.catalog_id)})}>Use in a new report</Link>}
      {item.catalog_id && <span>Catalog ID {item.catalog_id}</span>}
    </li>)}</ul>{items.length===0 && <p>No proposals yet.</p>}</>}
    {auth===null && !error && <p role="status">Checking your session…</p>}
    <p className="error" role="alert">{error}</p>
  </>;
}
