'use client';
import Link from 'next/link';
import {useEffect,useState,type FormEvent} from 'react';
import {api,request,errorMessage} from '@/lib/browser';
import type {Group} from '@/lib/groups';

export default function ReviewGroups() {
  const [rows,setRows]=useState<Group[]|null>(null);
  const [busy,setBusy]=useState(false);
  const [notice,setNotice]=useState('');
  const [error,setError]=useState('');
  useEffect(()=>{
    let active=true;
    request<Group[]>(api+'help-groups/review-queue/').then(value=>{if(active)setRows(value);})
      .catch(cause=>{if(active)setError(errorMessage(cause));});
    return ()=>{active=false;};
  },[]);
  async function review(event:FormEvent<HTMLFormElement>, id:number) {
    event.preventDefault();
    const submitter=(event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
    if(!submitter) return;
    const status=submitter.value;
    const reason=String(new FormData(event.currentTarget).get('reason') || '');
    setBusy(true);setError('');setNotice('');
    try{
      await request(api+'help-groups/'+id+'/review/','POST',{status,reason,expected_status:'SUGGESTED'});
      setRows(current=>current?.filter(row=>row.id!==id) ?? null);setNotice(status==='OPEN'?'Group opened.':'Group declined.');
    }catch(cause){setError(errorMessage(cause));}
    finally{setBusy(false);}
  }
  return <><section className="intro"><Link href="/moderation">Report moderation</Link><h1>Review support groups</h1></section>
    <p role="status">{notice}</p><p role="alert" className="error">{error}</p>
    {!rows && !error && <p>Loading proposals…</p>}
    {rows?.length===0 && <p className="notice">No support groups are awaiting review.</p>}
    {rows?.map(row=><article className="notice" key={row.id}><h2>{row.title}</h2>
      <p>{row.component.name} · {row.distribution}</p><p className="prose">{row.description}</p>
      <form className="editor" onSubmit={event=>review(event,row.id)}>
        <label>Decision reason<textarea name="reason" required maxLength={2000}/></label>
        <div className="actions"><button disabled={busy} value="OPEN">Open group</button>
        <button disabled={busy} value="DECLINED">Decline group</button></div>
      </form></article>)}</>;
}
