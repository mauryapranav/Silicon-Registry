import Link from 'next/link';
import {featureName, featureStatus, ResultEvidence} from '@/components/compatibility';
import {name, read, type Hardware, type Report, type Page, type FeatureSummary} from '@/lib/api';
import {selection} from '@/lib/catalog.mjs';

type Query = {ids?: string; distribution?: string; showcase?: string};
type Distribution = {id: number; name: string; version: string};

export default async function Compare({searchParams}: {searchParams: Promise<Query>}) {
  const query = await searchParams;
  const showcase = query.showcase === '1' && process.env.REGISTRY_DEMO_DATA === 'True'
    ? await read<Page<Hardware>>('machines/?limit=3')
    : null;
  const ids = showcase ? showcase.results.map(row => 'machine:' + row.id) : selection(query.ids);
  const distribution = typeof query.distribution === 'string' ? query.distribution.trim().slice(0, 300) : '';
  const [columns, distributions] = await Promise.all([
    Promise.all(ids.map(async key => {
      const [kind, id] = key.split(':');
      const scope = new URLSearchParams({kind, id, distribution});
      const [hardware, reports, summary] = await Promise.all([
        read<Hardware>((kind === 'machine' ? 'machines' : 'components') + '/' + id + '/'),
        read<Page<Report>>('hardware-reports/?' + scope),
        read<FeatureSummary>('feature-summary/?' + scope),
      ]);
      return {key, id, kind, hardware, reports, summary};
    })),
    ids.length ? read<Distribution[]>('distros/') : Promise.resolve(null),
  ]);
  const features = [...new Set(columns.flatMap(column => column.summary?.groups.map(group => group.feature) ?? []))];
  features.sort((a, b) => featureName(a).localeCompare(featureName(b)));
  const compareUrl = (keys: string[]) => '/compare?' + new URLSearchParams({ids: keys.join(','), distribution});
  return <>
    <section className="window"><div className="titlebar">compare.sh</div><div className="pad"><section className="intro compare-intro"><Link href={'/?ids=' + encodeURIComponent(ids.join(','))}>Back to hardware</Link>
      <h1>Compare hardware</h1><p>Review feature outcomes side by side for up to three devices.</p></section></div></section>
    {!columns.length ? <p className="notice">Add hardware to your comparison from the <Link href="/">catalog</Link>.</p> : <>
      <form className="search comparison-filter">
        <input type="hidden" name="ids" value={ids.join(',')}/>
        <label>Linux distribution release<input name="distribution" list="comparison-releases" defaultValue={distribution} placeholder="All distributions"/></label>
        <datalist id="comparison-releases">{(distributions ?? []).map(row =>
          <option key={row.id} value={row.name + ' ' + row.version}/>)}</datalist>
        <button>Apply filter</button>
        {distribution && <Link href={'/compare?' + new URLSearchParams({ids:ids.join(',')})}>Clear filter</Link>}
      </form>
      <div className="compatibility-card"><div className="titlebar">compatibility.db</div>
        <div className="compatibility-heading"><h2>Compatibility side by side</h2>
          <span>{distribution || 'All tested distributions'}</span></div>
        <p className="compatibility-context">Highlighted rows differ across devices. Expand Evidence to see kernels, test dates, and individual reports.</p>
        <div className="table-scroll comparison-scroll" role="region" tabIndex={0} aria-label="Hardware compatibility comparison">
          <table className="compatibility-table comparison-matrix" aria-label="Feature outcomes by hardware">
            <thead><tr><th scope="col">Feature</th>{columns.map(column =>
              <th scope="col" key={column.key}>{column.hardware ? <Link href={'/hardware/' + column.kind + '/' + column.id + (distribution ? '?' + new URLSearchParams({distribution}) : '')}>{name(column.hardware)}</Link> : 'Unavailable'}
                <Link className="compare-remove" aria-label={'Remove ' + (column.hardware ? name(column.hardware) : column.key)} href={compareUrl(ids.filter(id => id !== column.key))}>Remove</Link>
              </th>)}</tr></thead>
            <tbody>{features.map(feature => {
              const results = columns.map(column => column.summary?.groups.filter(group => group.feature === feature) ?? []);
              const availableResults = results.filter((_, index) => columns[index].summary !== null);
              const differs = new Set(availableResults.map(groups => featureStatus(groups).label)).size > 1;
              return <tr key={feature} className={differs ? 'comparison-diff' : undefined}>
                <th scope="row">{featureName(feature)}{differs && <small>Differs</small>}</th>
                {results.map((groups, index) => <td key={columns[index].key}>
                  {columns[index].summary ? <ResultEvidence groups={groups}/> : 'Results unavailable'}
                </td>)}
              </tr>;
            })}
            <tr><th scope="row">Published reports</th>{columns.map(column =>
              <td key={column.key}><strong>{column.reports?.count ?? '—'}</strong></td>)}</tr></tbody>
          </table>
        </div>
        {!features.length && <p className="compatibility-context">No feature results match these devices and filters.</p>}
        {columns.some(column => column.summary?.truncated) && <p className="compatibility-context">Some results were limited to recent observations.</p>}
      </div>
    </>}
  </>;
}
