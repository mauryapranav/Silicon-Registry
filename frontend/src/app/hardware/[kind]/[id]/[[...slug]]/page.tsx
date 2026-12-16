import Link from 'next/link';
import {ReportCard} from '@/components/compatibility';
import {notFound} from 'next/navigation';
import {name, read, type Hardware, type Report, type Page, type FeatureSummary} from '@/lib/api';

type CatalogSource = {url:string; title:string; accessed_on:string; sku:string|null};

export default async function Detail({params,searchParams}: {
  params: Promise<{kind:string;id:string}>; searchParams:Promise<{variant?:string;distribution?:string;kernel?:string;tested_since?:string}>;
}) {
  const {kind, id} = await params;
  if (!['machine','component'].includes(kind) || !/^[1-9][0-9]{0,14}$/.test(id)) notFound();
  const query = await searchParams;
  const value = query.variant;
  const distribution = typeof query.distribution === 'string' ? query.distribution.slice(0,300) : '';
  const kernel = typeof query.kernel === 'string' ? query.kernel.slice(0,300) : '';
  const testedSince = typeof query.tested_since === 'string' ? query.tested_since : '';
  const variant = kind === 'machine' && value && /^[1-9][0-9]{0,14}$/.test(value) ? value : '';
  const filters = new URLSearchParams({kind,id,variant,distribution,kernel,tested_since:testedSince});
  const [hardware, reports, summary, sources] = await Promise.all([
    read<Hardware>((kind === 'machine' ? 'machines' : 'components') + '/' + id + '/'),
    read<Page<Report>>('hardware-reports/?' + filters),
    read<FeatureSummary>('feature-summary/?' + filters),
    read<CatalogSource[]>('catalog/' + kind + '/' + id + '/sources/?' + new URLSearchParams({variant})),
  ]);
  if (!hardware) notFound();
  return <><section className="intro"><Link href="/">Browse hardware</Link><h1>{name(hardware)}</h1>
    <p>{[hardware.series, hardware.type, hardware.driver].filter(Boolean).join(' / ')}</p>
    <Link href={'/contribute?' + filters}>Add a report</Link></section>
    <form className="search detail-filters">
      <label>Distribution release<input name="distribution" defaultValue={distribution} placeholder="Fedora 43"/></label>
      <label>Kernel<input name="kernel" defaultValue={kernel} placeholder="All kernels"/></label>
      <label>Tested since<input type="date" name="tested_since" defaultValue={testedSince}/></label>
      {!!hardware.variants?.length &&
      <label>Tested variant<select name="variant" defaultValue={variant}>
        <option value="">All variants</option>
        {hardware.variants.map(item=><option key={item.id} value={item.id}>{item.name} ({item.sku})</option>)}
      </select></label>}
      <button>Filter results</button>
    </form>
    <ReportCard summary={summary}/>
    {!!sources?.length && <section className="notice"><h2>Hardware identity sources</h2>
      <p>These links document the catalog identity. Compatibility below comes from published Linux test results.</p>
      <ul>{sources.map((source, index)=><li key={index}>
        <a href={source.url}>{source.title}</a>{source.sku && ' · ' + source.sku}
        {' · Reviewed '}{source.accessed_on}
      </li>)}</ul>
    </section>}
    <h2>Published reports</h2>
    {reports?.results.length ? <ul className="rows">{reports.results.map(report => <li key={report.id}>
      <div><Link className="result" href={'/reports/' + report.id}>{report.title}</Link>
      <p>{report.evidence?.environment?.distro_release || 'Distribution not recorded'} · {report.evidence?.environment?.kernel || report.kernel_version || 'Kernel not recorded'}</p></div>
    </li>)}</ul> : <p className="notice">No published reports for this hardware yet.</p>}
  </>;
}
