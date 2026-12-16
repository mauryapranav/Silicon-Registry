import {notFound} from 'next/navigation';
import {read, type Report} from '@/lib/api';
import Link from 'next/link';
import {Discussion} from './discussion';

export default async function Detail({params}: {params: Promise<{id: string}>}) {
  const {id} = await params;
  if (!/^[1-9][0-9]{0,14}$/.test(id)) notFound();
  const report = await read<Report>('reports/' + id + '/');
  if (!report) notFound();
  const e = report.evidence;
  return <><section className="intro"><Link href="/">Browse hardware</Link><h1>{report.title}</h1>{e?.subject?.label && <p>{e.subject.label}</p>}
    <p>{e?.environment?.distro_release || 'Distribution not recorded'} · {e?.environment?.kernel || report.kernel_version || 'Kernel not recorded'}{e?.environment?.test_date ? ' · Tested ' + e.environment.test_date : ''}</p></section>
    {report.user_details && <p>Reported by <Link href={'/contributors/'+report.user_details.id}>{report.user_details.username}</Link></p>}
    {report.compatibility && <div className="notice">
      <strong>{report.compatibility.score === null ? 'No tested result to score' : report.compatibility.score+' / 100'}</strong>
      <p>{report.compatibility.tested} tested · {report.compatibility.not_tested} not tested · {report.compatibility.not_present} not present</p>
      <Link href="/scoring">How scoring works</Link></div>}
    {!e && <p className="notice">Legacy report. Some test details may be missing.{report.boot_status && ' Original rating: ' + report.boot_status + '.'}</p>}
    {!!report.evidence_files?.length && <><h2>Evidence files</h2>
      <ul>{report.evidence_files.map(asset=><li key={asset.id}><a href={asset.url}>{asset.filename}</a></li>)}</ul></>}
    <p className="prose">{e?.notes ?? report.description}</p>
    {!!e?.observations?.length && <><h2>Feature observations</h2><ul className="rows">{e.observations.map((item, i) => <li key={i}><div><strong>{item.feature}</strong><p>{item.notes}</p><p>{item.workaround}</p><p>{item.evidence}</p></div><span>{item.outcome.replaceAll('_',' ')}</span></li>)}</ul></>}
    <Discussion key={report.id} reportId={report.id}/>
  </>;
}
