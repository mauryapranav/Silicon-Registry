'use client';

import Link from 'next/link';
import {useEffect,useState,type FormEvent} from 'react';
import {api,request,session,errorMessage,type Session} from '@/lib/browser';
import type {Group,Message} from '@/lib/groups';

type Messages = {results:Message[];next:string|null;previous:string|null};
export function Thread({group}: {group:Group}) {
  const path=api+'help-groups/'+group.id+'/';
  const [auth,setAuth]=useState<Session|null>(null);
  const [current,setCurrent]=useState(group);
  const [messages,setMessages]=useState<Messages|null>(null);
  const [page,setPage]=useState(1);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  useEffect(()=>{
    let active=true;
    Promise.all([session(),request<Group>(path)]).then(([actor,state])=>{
      if(active){setAuth(actor);setCurrent(state);}
    }).catch(cause=>{if(active)setError(errorMessage(cause));});
    return ()=>{active=false;};
  },[path]);
  useEffect(()=>{
    let active=true;
    request<Messages>(path+'messages/?page='+page).then(result=>{if(active)setMessages(result);})
      .catch(cause=>{if(active)setError(errorMessage(cause));});
    return ()=>{active=false;};
  },[path,page]);
  async function run(action:()=>Promise<void>) {
    setBusy(true);setError('');setNotice('');
    try {await action();}catch(cause){setError(errorMessage(cause));}
    finally{setBusy(false);}
  }
  async function membership() {
    await request(path+'membership/',current.joined?'DELETE':'POST',{});
    setCurrent(await request<Group>(path));
    setNotice(current.joined?'You left this group.':'You joined this group.');
  }
  async function post(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form=event.currentTarget;
    const content=String(new FormData(form).get('content') || '');
    await run(async()=>{
      await request(path+'messages/','POST',{content});
      setPage(1);setMessages(await request<Messages>(path+'messages/'));
      form.reset();setNotice('Message posted.');
    });
  }
  const canReview=['ADMIN','MAINTAINER'].includes(auth?.user?.role_type || '');
  return <><div className="actions">
    {!auth?.authenticated && <Link href="/login">Sign in to join</Link>}
    {auth?.authenticated && (current.status==='OPEN'||current.joined) &&
      <button disabled={busy} onClick={()=>run(membership)}>{current.joined?'Leave group':'Join group'}</button>}
    {canReview && <details><summary>Moderate group</summary>
      <form className="editor" onSubmit={event=>{
        event.preventDefault();
        const reason=String(new FormData(event.currentTarget).get('reason') || '');
        void run(async()=>{
          const status=current.status==='OPEN'?'RESOLVED':'OPEN';
          await request(path+'review/','POST',{status,reason,expected_status:current.status});setCurrent(await request<Group>(path));
          setNotice(status==='OPEN'?'Group reopened.':'Group marked resolved.');
        });
      }}>
        <label>Reason<textarea name="reason" required maxLength={2000}/></label>
        <button disabled={busy}>{current.status==='OPEN'?'Mark resolved':'Reopen group'}</button>
      </form></details>}
  </div><p role="status">{notice}</p><p role="alert" className="error">{error}</p>
    <h2>Discussion</h2><p>{current.status === 'OPEN' ? 'Open' : 'Resolved'} · {current.members ?? 0} members</p>
    {!messages && !error && <p>Loading discussion…</p>}
    {messages && (messages.results.length ? <ul className="rows">{messages.results.map(message=><li key={message.id}>
      <div>{message.author ? <Link href={'/contributors/'+message.author.id}>{message.author.username}</Link> : 'Deleted contributor'}
        <time className="message-time" dateTime={message.created_at}>{message.created_at.slice(0,10)}</time>
        <p className="prose">{message.content}</p></div></li>)}</ul> : <p>No messages yet.</p>)}
    {messages && <nav className="pager" aria-label="Discussion pages">
      {messages.previous && <button onClick={()=>setPage(page-1)}>Newer messages</button>}
      {messages.next && <button onClick={()=>setPage(page+1)}>Older messages</button>}</nav>}
    {current.status==='OPEN' && current.joined && <form className="editor" onSubmit={post}>
      <label>Public message<textarea name="content" required maxLength={4000} disabled={busy}/></label>
      <button disabled={busy}>Post message</button></form>}
  </>;
}
