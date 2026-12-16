'use client';
import Link from 'next/link';
import type {HardwareVariant} from '@/lib/api';
import type {components} from '@/lib/contract';
import {useEffect, useState, type FormEvent} from 'react';
import {api, errorMessage, request, session} from '@/lib/browser';

type Observation = components['schemas']['Observation'];
type Doc = components['schemas']['Document'];
type Draft = components['schemas']['Draft'];
type Preview = components['schemas']['Preview'];
const empty: Observation = {feature:'', outcome:'not_tested', notes:'', workaround:'', evidence:''};

export function Editor({draftId, reportId, kind, hardwareId, variantId}: {draftId?: number;reportId?: number;kind?: string;hardwareId?: number;variantId?:number}) {
  const [signedIn, setSignedIn] = useState<boolean | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [doc,setDoc] = useState<Doc>({subject: {kind: kind === 'component' ? 'component' : 'oem',
    ...(kind === 'component' ? {component_id: hardwareId} : {machine_id: hardwareId, variant_id: variantId})}, observations:[]});
  const [variants,setVariants] = useState<HardwareVariant[]>([]);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [busy,setBusy] = useState(false);
  const [dirty,setDirty] = useState(false);
  const [done,setDone] = useState<number | null>(null);
  const [status,setStatus] = useState('');
  const [error,setError] = useState('');
  const [submitKey,setSubmitKey] = useState('');
  useEffect(() => {
    let active = true;
    session().then(async value => {
      if (!active) return;
      setSignedIn(value.authenticated);
      if (value.authenticated && draftId) {
        const row = await request<Draft>(api + 'drafts/' + draftId + '/');
        if (active) {setDraft(row);setDoc(row.document);}
      }
    }).catch(cause => {if (active) setError(errorMessage(cause));});
    return () => {active = false;};
  }, [draftId]);
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => {event.preventDefault();event.returnValue = '';};
    window.addEventListener('beforeunload',warn);
    return () => window.removeEventListener('beforeunload',warn);
  }, [dirty]);
  const machineId = doc.subject?.kind === 'oem' ? doc.subject.machine_id : null;
  useEffect(() => {
    if (!machineId) return;
    let active = true;
    request<{variants:HardwareVariant[]}>(api+'machines/'+machineId+'/').then(row=>{
      if (active) setVariants(row.variants);
    }).catch(()=>{if(active)setVariants([]);});
    return () => {active=false;};
  },[machineId]);
  function change(update: Doc) {
    setDoc(update);setDirty(true);setPreview(null);setStatus('Unsaved changes');
  }
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);setError('');
    try {
      const current = draft || await request<Draft>(api + 'drafts/', 'POST', reportId ? {report_id:reportId} : {});
      setDraft(current);
      const row = await request<Draft>(api + 'drafts/' + current.id + '/', 'PUT', {version:current.version,document:doc});
      setDraft(row);setDirty(false);setStatus('Draft saved');setSubmitKey('');
      const check = await request<Preview>(api + 'drafts/' + row.id + '/preview/', 'POST',{version:row.version});
      setPreview(check);
    } catch (cause) {setError(errorMessage(cause));}
    finally {setBusy(false);}
  }
  async function upload(file: File) {
    if (!draft || busy) return;
    const data = new FormData();
    data.set('file', file);
    data.set('version', String(draft.version));
    setBusy(true);setError('');setPreview(null);
    try {
      const row = await request<Draft>(api + 'drafts/' + draft.id + '/assets/', 'POST', data);
      setDraft(row);setSubmitKey('');setStatus(dirty ? 'File saved. Other changes remain unsaved.' : 'Evidence file saved');
    } catch (cause) {setError(errorMessage(cause));}
    finally {setBusy(false);}
  }
  async function removeAsset(assetId: number) {
    if (!draft) return;
    setBusy(true);setError('');setPreview(null);
    try {
      const row = await request<Draft>(api + 'drafts/' + draft.id + '/assets/' + assetId + '/', 'DELETE', {version: draft.version});
      setDraft(row);setSubmitKey('');setStatus(dirty ? 'File removed. Other changes remain unsaved.' : 'Evidence file removed');
    } catch (cause) {setError(errorMessage(cause));}
    finally {setBusy(false);}
  }
  async function discard() {
    if (!draft || busy || !window.confirm('Discard this draft and its evidence files?')) return;
    setBusy(true);setError('');
    try {
      await request(api + 'drafts/' + draft.id + '/', 'DELETE', {version:draft.version});
      setDirty(false);
      window.location.assign('/account');
    } catch (cause) {setError(errorMessage(cause));}
    finally {setBusy(false);}
  }
  async function submit() {
    if (!preview?.valid || !draft || dirty) return;
    setBusy(true);setError('');
    const key = submitKey || crypto.randomUUID();
    setSubmitKey(key);
    try {
      const result = await request<{report_id: number}>(api + 'drafts/' + draft.id + '/submit/', 'POST',
        {version:draft.version,operation_key:key});
      setDone(result.report_id);
    } catch (cause) {setError(errorMessage(cause));}
    finally {setBusy(false);}
  }
  async function openCorrection() {
    if (!reportId) return;
    setBusy(true);setError('');
    try {
      const row = await request<Draft>(api + 'drafts/', 'POST', {report_id:reportId});
      setDraft(row);setDoc(row.document);
    } catch (cause) {setError(errorMessage(cause));}
    finally {setBusy(false);}
  }
  if (signedIn === null) return <p role="status">{error || 'Checking your sessionÃ¢â‚¬Â¦'}</p>;
  if (!signedIn) return <p><Link href="/login">Sign in</Link> to contribute a report.</p>;
  if (done) return <p className="notice">Report #{done} is awaiting review. <Link href="/account">View your contributions</Link>.</p>;
  if (draftId && !draft) return <p role="status">{error || 'Loading draftÃ¢â‚¬Â¦'}</p>;
  if (reportId && !draft) return <><button onClick={openCorrection} disabled={busy}>Open correction draft</button><p role="alert">{error}</p></>;
  const subject: NonNullable<Doc['subject']> = doc.subject || {kind:'oem'};
  const observations = doc.observations || [];
  return <form className="editor" onSubmit={save}>
    <fieldset disabled={busy}><legend>Hardware</legend>
      <label>Report title<input maxLength={160} value={doc.title || ''} onChange={event=>change({...doc,title:event.target.value})}/></label>
      <label>Hardware type<select value={subject.kind} onChange={event=>change({...doc,subject:{kind:event.target.value as NonNullable<Doc['subject']>['kind']}})}>
        <option value="oem">Computer from the catalog</option><option value="component">Standalone component</option><option value="custom">Custom desktop</option>
      </select></label>
      {subject.kind === 'custom' ? <label>Build name<input value={subject.label || ''} onChange={event=>change({...doc,subject:{...subject,label:event.target.value}})} /></label> : <label>Catalog ID<input type="number" min="1" value={(subject.kind === 'oem' ? subject.machine_id : subject.component_id) || ''}
        onChange={event=>change({...doc,subject:{kind:subject.kind,[subject.kind === 'oem' ? 'machine_id' : 'component_id']:Number(event.target.value)||undefined}})} /></label>}
      {!!machineId && !!variants.length && <label>Exact tested variant<select value={subject.variant_id || ''}
        onChange={event=>change({...doc,subject:{...subject,variant_id:Number(event.target.value)||undefined}})}>
        <option value="">Variant not recorded</option>{variants.map(row=><option value={row.id} key={row.id}>{row.name} ({row.sku})</option>)}
      </select></label>}
      <Link href="/" target="_blank"  rel="noopener">Browse catalog in a new tab</Link>
      <Link href="/catalog-proposals" target="_blank" rel="noopener">Suggest missing hardware in a new tab</Link>
    </fieldset>
    <fieldset disabled={busy}><legend>Linux environment</legend>
      {([['distro_release','Distribution release'],['kernel','Tested kernel'],['test_date','Test date']] as const).map(([field,label])=>
        <label key={field}>{label}<input type={field==='test_date'?'date':'text'} value={doc.environment?.[field] || ''}
          onChange={event=>change({...doc,environment:{...doc.environment,[field]:event.target.value}})} /></label>)}
    </fieldset>
    <fieldset disabled={busy}><legend>Feature results</legend>
      {observations.map((row,index) => <fieldset key={index}><legend>Feature {index+1}</legend>
        <label>Feature<input maxLength={80} value={row.feature} onChange={event=>edit(index,{feature:event.target.value})} /></label>
        <label>Outcome<select value={row.outcome} onChange={event=>edit(index,{outcome:event.target.value as Observation['outcome']})}>
          <option value="not_tested">Not tested</option><option value="works">Works out of box</option><option value="workaround">Works with a workaround</option>
          <option value="issues">Has issues</option><option value="fails">Fails</option><option value="not_present">Not present</option>
        </select></label>
        {row.outcome === 'workaround' && <label>Workaround<textarea value={row.workaround || ''} onChange={event=>edit(index,{workaround:event.target.value})}/></label>}
        <label>Feature notes<textarea value={row.notes || ''} onChange={event=>edit(index,{notes:event.target.value})} /></label>
        <label>Evidence or reference<textarea value={row.evidence || ''} onChange={event=>edit(index,{evidence:event.target.value})} /></label>
        <button type="button" onClick={()=>change({...doc,observations:observations.filter((_,i)=>i!==index)})}>Remove feature</button></fieldset>)}
      {observations.length < 100 && <button type="button" onClick={()=>change({...doc,observations:[...observations,empty]})}>Add feature</button>}
    </fieldset>
    <label>Report notes<textarea disabled={busy} value={doc.notes || ''} onChange={event=>change({...doc,notes:event.target.value})} /></label>
    {draft && <fieldset disabled={busy}><legend>Evidence files</legend>
      <p>Save up to five text files or images of 5 MiB each.</p>
      <ul>{draft.assets?.map(asset=><li key={asset.id}><a href={asset.url}>{asset.filename}</a> <button type="button" onClick={()=>removeAsset(asset.id)}>Remove file</button></li>)}</ul>
      {(draft.assets?.length || 0) < 5 && <label>Upload evidence<input type="file" accept=".txt,image/png,image/jpeg,image/webp"
        onChange={event=>{const file=event.currentTarget.files?.[0];event.currentTarget.value='';if(file) void upload(file);}} /></label>}
    </fieldset>}
    <p role="status" className="status">{status}</p><p role="alert" className="error">{error}</p>
    <div className="actions"><button disabled={busy}>Save and preview</button>
      {draft && <button type="button" onClick={discard} disabled={busy}>Discard draft</button>}
      {preview?.valid && <button type="button" onClick={submit} disabled={busy}>Submit for review</button>}</div>
    {preview && <section className="notice"><h2>Saved preview</h2>
      {preview.errors.length > 0 && <ul>{preview.errors.map(message=><li key={message}>{message}</li>)}</ul>}
      <p>{preview.document.title}</p><p>{preview.document.environment?.distro_release} {preview.document.environment?.kernel}</p>
      <ul>{preview.document.observations?.map((row,index)=><li key={index}>{row.feature}: {row.outcome.replaceAll('_',' ')}</li>)}</ul>
    </section>}
  </form>;
  function edit(index: number, update: Partial<Observation>) {
    change({...doc,observations:observations.map((row,i)=>i===index?{...row,...update}:row)});
  }
}
