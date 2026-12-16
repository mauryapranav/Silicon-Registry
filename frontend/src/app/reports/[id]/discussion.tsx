'use client';

import Link from 'next/link';
import {useEffect,useState,type FormEvent} from 'react';
import {api,request,errorMessage,session} from '@/lib/browser';

type Comment = {id:number; content:string; user_details:{username:string}|null};

export function Discussion({reportId}: {reportId:number}) {
  const [rows,setRows]=useState<Comment[]>([]);
  const [loggedIn,setLoggedIn]=useState(false);
  const [loaded,setLoaded]=useState(false);
  const [busy,setBusy]=useState(false);
  const [status,setStatus]=useState('');
  const [error,setError]=useState('');
  const path=api+'reports/'+reportId+'/';
  useEffect(()=>{
    let active=true;
    Promise.all([request<{results:Comment[]}>(path+'discussion/'),session()]).then(([data,user])=>{
      if(active){setRows(data.results);setLoggedIn(user.authenticated);setLoaded(true);}
    }).catch(cause=>{if(active)setError(errorMessage(cause));});
    return ()=>{active=false;};
  },[path]);
  async function send(event:FormEvent<HTMLFormElement>, action:'discussion'|'flag') {
    event.preventDefault();
    const form=event.currentTarget;
    setBusy(true);setError('');setStatus('');
    try {
      const result=await request<Comment>(path+action+'/','POST',Object.fromEntries(new FormData(form)));
      if(action==='discussion')setRows(current=>[result,...current]);
      setStatus(action==='flag'?'Report flagged for moderator review.':'Comment posted.');
      form.reset();
    } catch(cause){setError(errorMessage(cause));}
    finally{setBusy(false);}
  }
  return <section><h2>Discussion</h2>
    {loaded && (rows.length ? <ul className="rows">{rows.map(row=><li key={row.id}>
      <div><strong>{row.user_details?.username || 'Deleted contributor'}</strong><p className="prose">{row.content}</p></div>
    </li>)}</ul> : <p>No comments yet.</p>)}
    {!loaded && !error && <p role="status">Loading discussion…</p>}
    {loaded && !loggedIn && <Link href="/login">Sign in to comment or flag</Link>}
    {loggedIn && <>
      <form className="editor" onSubmit={event=>send(event,'discussion')}>
        <label>Comment<textarea name="content" required maxLength={4000} disabled={busy}/></label>
        <button disabled={busy}>Post comment</button>
      </form>
      <details><summary>Flag this report</summary>
        <form className="editor" onSubmit={event=>send(event,'flag')}>
          <label>Reason<select name="reason"><option value="SPAM">Spam</option><option value="INCORRECT">Incorrect evidence</option>
            <option value="MISLEADING">Misleading</option><option value="DUPLICATE">Duplicate</option><option value="OTHER">Other</option></select></label>
          <label>Details<textarea name="details" maxLength={2000} /></label>
          <button disabled={busy}>Send flag</button>
        </form></details>
    </>}
    <p role="status">{status}</p><p role="alert" className="error">{error}</p>
  </section>;
}
