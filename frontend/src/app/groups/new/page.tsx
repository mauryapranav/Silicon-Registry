'use client';

import Link from 'next/link';
import {useEffect,useState,type FormEvent} from 'react';
import {api,request,session,errorMessage} from '@/lib/browser';
import type {Group} from '@/lib/groups';

type Component = {id:number;name:string};
type Distribution = {id:number;name:string;version:string};
export default function NewGroup() {
  const [signedIn,setSignedIn]=useState<boolean|null>(null);
  const [proposals,setProposals]=useState<Group[]>([]);
  const [components,setComponents]=useState<Component[]>([]);
  const [distributions,setDistributions]=useState<Distribution[]>([]);
  const [search,setSearch]=useState('');
  const [component,setComponent]=useState('');
  const [done,setDone]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  useEffect(()=>{
    let active=true;
    session().then(async actor=>{
      if(!active)return;
      setSignedIn(actor.authenticated);
      if(actor.authenticated){
        const [rows,groups]=await Promise.all([
          request<Distribution[]>(api+'distros/'),request<Group[]>(api+'help-groups/my-proposals/'),
        ]);
        if(active){setDistributions(rows);setProposals(groups);}
      }
    }).catch(cause=>{if(active)setError(errorMessage(cause));});
    return ()=>{active=false;};
  },[]);
  async function find(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();setError('');setBusy(true);
    try {
      const result=await request<{results:Component[]}>(api+'components/?'+new URLSearchParams({search,limit:'20'}));
      setComponents(result.results);setComponent(result.results[0]?.id.toString() || '');
    } catch(cause){setError(errorMessage(cause));}
    finally{setBusy(false);}
  }
  async function propose(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();setError('');setBusy(true);
    const form=new FormData(event.currentTarget);
    try {
      await request(api+'help-groups/','POST',{title:form.get('title'),description:form.get('description'),
        component:Number(component), distribution:Number(form.get('distribution'))});
      setDone(true);
      setProposals(await request<Group[]>(api+'help-groups/my-proposals/'));
    } catch(cause){setError(errorMessage(cause));}
    finally{setBusy(false);}
  }
  return <><section className="intro"><Link href="/groups">Support groups</Link><h1>Propose a support group</h1>
    <p>Choose the affected component and distribution. A different contributor with moderator access reviews your request.</p></section>
    <p role="alert" className="error">{error}</p>
    {signedIn===false && <Link href="/login">Sign in to propose a group</Link>}
    {signedIn===null && !error && <p>Checking your session…</p>}
    {done && <p className="notice" role="status">Your proposal is awaiting moderator review.</p>}
    {signedIn && !done && <>
      <form className="search" onSubmit={find}><label>Find a component<input value={search} onChange={e=>setSearch(e.target.value)}/></label>
        <button disabled={busy}>Look up components</button></form>
      <form className="editor" onSubmit={propose}><label>Component<select aria-label="Component" required value={component} onChange={e=>setComponent(e.target.value)}>
        <option value="">Select a search result</option>{components.map(row=><option key={row.id} value={row.id}>{row.name}</option>)}</select></label>
        <label>Distribution release<select aria-label="Distribution release" required name="distribution"><option value="">Select a release</option>
        {distributions.map(row=><option key={row.id} value={row.id}>{row.name} {row.version}</option>)}</select></label>
        <label>Group title<input name="title" required minLength={8} maxLength={200}/></label>
        <label>What is the issue?<textarea name="description" required minLength={20} maxLength={4000}/></label>
        <button disabled={busy}>Send proposal</button></form>
      {!distributions.length && <p>A distribution release must be added to the catalog before proposing a group.</p>}
    </>}
    {signedIn && <><h2>Your group proposals</h2>{proposals.length ? <ul className="rows">{proposals.map(group=><li key={group.id}>
      <div>{['OPEN','RESOLVED'].includes(group.status) ? <Link href={'/groups/'+group.id}>{group.title}</Link> : <strong>{group.title}</strong>}
      {group.review_reason && <p>{group.review_reason}</p>}</div><span>{group.status==='SUGGESTED'?'Awaiting review':group.status.toLowerCase()}</span>
    </li>)}</ul> : <p>No group proposals yet.</p>}</>}
  </>;
}
