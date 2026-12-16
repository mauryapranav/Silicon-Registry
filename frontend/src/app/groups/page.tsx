import Link from 'next/link';
import {read,type Page} from '@/lib/api';
import type {Group} from '@/lib/groups';
import {pageNumber} from '@/lib/catalog.mjs';

export default async function Groups({searchParams}: {searchParams:Promise<{q?:string;page?:string}>}) {
  const query = await searchParams;
  const q = typeof query.q === 'string' ? query.q.slice(0,160) : '';
  const page = pageNumber(query.page);
  const groups = await read<Page<Group>>('help-groups/?'+new URLSearchParams({search:q,page:String(page)}));
  const href = (value:number) => '/groups?'+new URLSearchParams({q,page:String(value)});
  return <><section className="intro"><h1>Support groups</h1>
    <p>Work through a specific Linux hardware issue with other contributors. Open and resolved threads are public.</p>
    <Link href="/groups/new">Propose a group</Link></section>
    <form className="search"><label>Search groups<input name="q" defaultValue={q}/></label><button>Search</button></form>
    <h2>{groups?.count ?? 0} groups</h2>
    {groups?.results.length ? <ul className="rows">{groups.results.map(group=><li key={group.id}>
      <div><Link className="result" href={'/groups/'+group.id}>{group.title}</Link><p>{group.component.name} · {group.distribution}</p></div>
      <span>{group.status==='OPEN'?'Open':'Resolved'} · {group.members} members</span></li>)}</ul>
      : <p className="notice">No support groups match this search.</p>}
    <nav className="pager" aria-label="Group result pages">{groups?.previous && <Link href={href(page-1)}>Previous</Link>}
      {groups?.next && <Link href={href(page+1)}>Next</Link>}</nav></>;
}
