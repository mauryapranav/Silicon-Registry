'use client';

import Link from 'next/link';
import {useEffect,useState,type FormEvent} from 'react';
import {api,request,errorMessage} from '@/lib/browser';

type Proposal = {id:number; kind:string; label:string; source_notes:string};

export default function CatalogReview() {
  const [rows,setRows]=useState<Proposal[]|null>(null);
  const [error,setError]=useState('');
  const [status,setStatus]=useState('');
  const [busy,setBusy]=useState(false);
  useEffect(()=>{
    let active=true;
    request<Proposal[]>(api+'moderation/catalog/').then(data=>{if(active)setRows(data);})
      .catch(cause=>{if(active)setError(errorMessage(cause));});
    return ()=>{active=false;};
  },[]);
  async function review(event:FormEvent<HTMLFormElement>, row:Proposal) {
    event.preventDefault();
    const submitter=(event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
    if (!submitter) return;
    const values=new FormData(event.currentTarget);
    setBusy(true);setError('');setStatus('');
    try {
      await request(api+'moderation/catalog/'+row.id+'/','POST',
        {verdict:submitter.value,reason:String(values.get('reason')),catalog_id:Number(values.get('catalog_id'))});
      setRows(current=>current?.filter(item=>item.id!==row.id) ?? null);
      setStatus('Catalog decision recorded.');
    } catch(cause){setError(errorMessage(cause));}
    finally{setBusy(false);}
  }
  return <><section className="intro"><h1>Review catalog proposals</h1>
    <p>Match a proposal to an existing catalog ID, or create the missing entry in Django admin before accepting.</p>
    <Link href="/moderation">Report review queue</Link></section>
    <p role="alert" className="error">{error}</p><p role="status">{status}</p>
    {!rows && !error && <p>Loading proposals…</p>}{rows?.length===0 && <p className="notice">No catalog proposals are awaiting review.</p>}
    {rows?.map(row=><article key={row.id} className="notice"><h2>{row.label}</h2>
      <p className="prose">{row.kind} - {row.source_notes || 'No identifying notes supplied'}</p>
      <form className="editor" onSubmit={event=>review(event,row)}>
        <label>Catalog ID for acceptance<input name="catalog_id" type="number" min="1" /></label>
        <label>Decision reason<textarea name="reason" required maxLength={2000}/></label>
        <div className="actions"><button disabled={busy} value="accept">Accept match</button>
        <button disabled={busy} value="reject">Reject proposal</button></div>
      </form></article>)}
  </>;
}
