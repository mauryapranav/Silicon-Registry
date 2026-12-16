'use client';
import Link from 'next/link';
import type {components} from '@/lib/contract';
import {useEffect,useState,type FormEvent} from 'react';
import {api,request,errorMessage} from '@/lib/browser';

type Pending = components['schemas']['Revision'] & {previous_publication?:components['schemas']['Document']|null};

export default function Moderation() {
  const [rows,setRows] = useState<Pending[]|null>(null);
  const [error,setError] = useState('');
  const [status,setStatus] = useState('');
  const [busy,setBusy] = useState(false);
  useEffect(()=>{
    let active=true;
    request<Pending[]>(api+'moderation/queue/').then(data=>{if(active)setRows(data);})
      .catch(cause=>{if(active)setError(errorMessage(cause));});
    return ()=>{active=false;};
  },[]);
  async function review(event:FormEvent<HTMLFormElement>, row:Pending) {
    event.preventDefault();
    const submitter = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
    if (!submitter) return;
    const reason = String(new FormData(event.currentTarget).get('reason') || '').trim();
    if (!reason) return;
    setBusy(true);setError('');setStatus('');
    try {
      await request(api+'revisions/'+row.id+'/decision/','POST',
        {verdict:submitter.value, reason, operation_key:crypto.randomUUID()});
      setRows(current=>current?.filter(item=>item.id!==row.id) ?? null);
      setStatus('Decision recorded.');
    } catch(cause){setError(errorMessage(cause));}
    finally{setBusy(false);}
  }
  return <><section className="intro"><h1>Review submissions</h1><div className="actions"><Link href="/account">Your account</Link><Link href="/moderation/catalog">Catalog proposals</Link><Link href="/moderation/groups">Support groups</Link></div></section>
    <p role="alert" className="error">{error}</p><p role="status">{status}</p>
    {!rows && !error && <p>Loading queue…</p>}{rows?.length===0 && <p className="notice">No submissions are waiting for review.</p>}
    {rows?.map(row=><article key={row.id} className="notice">
      <h2>{row.document.title}</h2>
      <p>{row.document.subject?.label || row.document.subject?.kind} · {row.document.environment?.distro_release}
        {' · '}{row.document.environment?.kernel}{' · '}{row.document.environment?.test_date}</p>
      <p className="prose">{row.document.notes}</p>
      {row.previous_publication && <details><summary>Compare with the currently published revision</summary>
        <div className="comparison"><section><h3>Currently published</h3>
          <p>{row.previous_publication.title}</p>
          <p>{row.previous_publication.environment?.distro_release} {row.previous_publication.environment?.kernel}</p>
          <ul>{row.previous_publication.observations?.map((entry,index)=><li key={index}>
            {entry.feature} - {entry.outcome.replaceAll('_',' ')}</li>)}</ul>
          <p className="prose">{row.previous_publication.notes}</p>
        </section><section><h3>Awaiting review</h3>
          <p>{row.document.title}</p><p>{row.document.environment?.distro_release} {row.document.environment?.kernel}</p>
          <ul>{row.document.observations?.map((entry,index)=><li key={index}>
            {entry.feature} - {entry.outcome.replaceAll('_',' ')}</li>)}</ul>
          <p className="prose">{row.document.notes}</p>
        </section></div>
      </details>}
      <ul className="rows">{row.document.observations?.map((item,index)=><li key={index}><div>
        <strong>{item.feature}</strong><p>{item.notes}</p><p>{item.workaround}</p><p>{item.evidence}</p></div><span>{item.outcome.replaceAll('_',' ')}</span></li>)}</ul>
      {!!row.assets?.length && <ul>{row.assets.map(asset=><li key={asset.id}><a href={asset.url}>{asset.filename}</a></li>)}</ul>}
      <form className="editor" onSubmit={event=>review(event,row)}>
        <label>Decision reason<textarea name="reason" required maxLength={2000}/></label>
        <div className="actions"><button disabled={busy} value="approve">Approve</button><button disabled={busy} value="reject">Reject</button></div>
      </form></article>)}
  </>;
}
