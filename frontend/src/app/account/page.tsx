'use client';
import Link from 'next/link';
import {useEffect, useState} from 'react';
import {api, request, session, errorMessage, type Session} from '@/lib/browser';

type Row = {id:number; report_id:number; document:{title?:string}; status?:string};
type Results = {drafts:Row[]; revisions:Row[]};

export default function Account() {
  const [auth,setAuth] = useState<Session|null>(null);
  const [results,setResults] = useState<Results|null>(null);
  const [error,setError] = useState('');
  const [busy,setBusy] = useState(false);
  const [withdrawing,setWithdrawing] = useState<number|null>(null);
  const [reason,setReason] = useState('');
  const [withdrawn,setWithdrawn] = useState<number[]>([]);

  async function withdraw(reportId: number) {
    setBusy(true);
    setError('');
    try {
      await request(api+'reports/'+reportId+'/retract/', 'POST',
        {reason, operation_key:crypto.randomUUID()});
      setWithdrawn(current=>[...current,reportId]);
      setWithdrawing(null);
      setReason('');
    } catch (cause) {setError(errorMessage(cause));}
    finally {setBusy(false);}
  }
  useEffect(() => {
    let active = true;
    session().then(async value => {
      if (!active) return;
      setAuth(value);
      if (value.authenticated) {
        const data = await request<Results>(api+'me/contributions/');
        if (active) setResults(data);
      }
    }).catch(cause=>{if(active)setError(errorMessage(cause));});
    return ()=>{active=false;};
  },[]);
  async function logout() {
    setBusy(true);setError('');
    try {
      await request('/_allauth/browser/v1/auth/session','DELETE');
      setAuth(await session());setResults(null);
    } catch (cause) {setError(errorMessage(cause));}
    finally {setBusy(false);}
  }
  return <><section className="intro"><h1>Your contributions</h1>
    {auth?.authenticated && <><p>Signed in as {auth.user?.username}</p><div className="actions">
      <Link href="/contribute">New report</Link>
      <Link href={'/contributors/'+auth.user?.id}>Public profile and reputation</Link>
      {['ADMIN','MAINTAINER'].includes(auth.user?.role_type || '') && <Link href="/moderation">Review submissions</Link>}
      <button disabled={busy} onClick={logout}>Sign out</button></div></>}
    {auth && !auth.authenticated && <Link href="/login">Sign in or create an account</Link>}
    {!auth && !error && <p role="status">Checking your session…</p>}
    <p role="alert" className="error">{error}</p></section>
    {withdrawing && <form className="editor notice" onSubmit={event=>{event.preventDefault();void withdraw(withdrawing);}}>
      <h2>Retract report #{withdrawing}</h2><p>This removes its evidence from the public registry.</p>
      <label>Reason<textarea value={reason} onChange={event=>setReason(event.target.value)} required maxLength={2000}/></label>
      <div className="actions"><button disabled={busy || !reason.trim()}>Confirm retraction</button>
      <button type="button" disabled={busy} onClick={()=>setWithdrawing(null)}>Cancel</button></div>
    </form>}
    {results && <><h2>Drafts</h2><ul className="rows">{results.drafts.map(row => <li key={row.id}>
      <Link href={'/contribute?draft='+row.id}>{row.document.title || 'Untitled report'}</Link></li>)}</ul>
      {results.drafts.length === 0 && <p>No saved drafts.</p>}
      <h2>Submitted revisions</h2><ul className="rows">{results.revisions.map(row => <li key={row.id}><div>
      <strong>{row.document.title || 'Untitled report'}</strong><p>{withdrawn.includes(row.report_id) || row.status === 'retracted' ? 'Retracted' : row.status === 'approve' ? 'Reviewed and accepted' : row.status === 'reject' ? 'Rejected' : row.status}</p></div>
      {row.status === 'approve' && !withdrawn.includes(row.report_id) && <>
        <Link href={'/reports/'+row.report_id}>Public report</Link>
        <button type="button" onClick={()=>{setWithdrawing(row.report_id);setReason('');}}>Retract report</button>
      </>}
      {withdrawn.includes(row.report_id) && <span>Retracted</span>}
      {row.status !== 'pending' && <Link href={'/contribute?report='+row.report_id}>Start a correction</Link>}</li>)}</ul>
      {results.revisions.length === 0 && <p>No submitted revisions.</p>}</>}
  </>;
}
