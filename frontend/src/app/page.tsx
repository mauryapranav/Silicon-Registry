import {Cpu, Laptop, Layers, Search} from 'lucide-react';
import Link from 'next/link';
import {name, read, type Hardware, type Page} from '@/lib/api';
import {pageNumber, selection, slug, toggleSelection} from '@/lib/catalog.mjs';

type Query = Promise<{q?: string; kind?: string; page?: string; ids?: string}>;
export default async function Catalog({searchParams}: {searchParams: Query}) {
  const query = await searchParams;
  const q = typeof query.q === 'string' ? query.q.slice(0, 200) : '';
  const kind = query.kind === 'component' ? 'component' : 'machine';
  const page = pageNumber(query.page);
  const ids = selection(query.ids);
  const params = new URLSearchParams({search: q, page: String(page), limit: '15'});
  const [result, other, releases] = await Promise.all([
    read<Page<Hardware>>((kind === 'machine' ? 'machines' : 'components') + '/?' + params),
    read<Page<Hardware>>((kind === 'machine' ? 'components' : 'machines') + '/?limit=1'),
    read<unknown[]>('distros/'),
  ]);
  const link = (newPage: number, newIds = ids.join(',')) => '/?' + new URLSearchParams({q, kind, page: String(newPage), ids: newIds});
  return <>
    <div className="tiles">
      <section className="window welcome">
        <div className="titlebar">welcome.sh</div>
        <div className="pad">
          <h1>Find hardware <br/><em>tested on Linux</em></h1>
          <p>Check device support by distribution, kernel and configuration.</p>
          <form className="search prompt">
            <label><span>registry@linux:~$</span><input name="q" aria-label="Manufacturer, model, SKU or component" defaultValue={q} placeholder="Model, SKU or component"/></label>
            <select aria-label="Hardware type" name="kind" defaultValue={kind}><option value="machine">Computers</option><option value="component">Components</option></select>
            <input type="hidden" name="ids" value={ids.join(',')}/><button><Search size={16}/> Search</button>
          </form>
        </div>
      </section>
      <aside className="window stats">
        <div className="titlebar">registry.fetch</div>
        <div className="pad">
          <strong>silicon@registry</strong>
          <div><Laptop/> Computers <b>{(kind === 'machine' ? result : other)?.count ?? '—'}</b></div>
          <div><Cpu/> Components <b>{(kind === 'component' ? result : other)?.count ?? '—'}</b></div>
          <div><Layers/> Distro releases <b>{releases?.length ?? '—'}</b></div>
          {q && <small>Search applies to {kind === 'machine' ? 'computers' : 'components'}.</small>}
          <Link href="/contribute">+ Add a report</Link>
        </div>
      </aside>
    </div>
    <section className="window catalog">
    <div className="titlebar">hardware.db</div>
    <div className="pad">
    <div className="section-head"><h2>{result ? result.count + ' results' : 'Page unavailable'}</h2><Link href={'/compare?ids=' + encodeURIComponent(ids.join(','))}>Compare ({ids.length}/3)</Link></div>
    {result?.results.length ? <ul className="rows">{result.results.map(row => {
      const key = kind + ':' + row.id;
      const active = ids.includes(key);
      const hardwareUrl = '/hardware/' + kind + '/' + row.id + '/' + slug(name(row));
      const exactVariant = row.variants?.find(variant => variant.sku.toLowerCase() === q.trim().toLowerCase());
      const detailUrl = exactVariant ? hardwareUrl + '?variant=' + exactVariant.id : hardwareUrl;
      return <li key={key}><div><Link className="result" href={detailUrl}>{name(row)}</Link>
        <p>{[row.series, row.type, row.driver].filter(Boolean).join(' / ')}</p>
        {exactVariant && <p>Exact SKU <strong>{exactVariant.sku}</strong></p>}
      </div>
      <span>{typeof row.report_count === 'number' && row.report_count + ' reports'}</span>
      {active || ids.length < 3 ? <Link aria-label={(active ? 'Remove ' : 'Compare ') + name(row)} href={link(page,toggleSelection(ids.join(','),key))}>{active ? 'Remove' : 'Compare'}</Link> : null}</li>;
    })}</ul> : <p className="notice">{result ? 'No hardware matches this search. Try the exact SKU, a shorter model name, or the other hardware type.' : 'Return to the first page to continue browsing.'}</p>}
    <nav className="pager" aria-label="Results pages">{result?.previous && <Link href={link(page-1)}>Previous</Link>}{result?.next && <Link href={link(page+1)}>Next</Link>}</nav>
    </div></section>
  </>;
}
