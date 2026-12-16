import Link from 'next/link';
import {read} from '@/lib/api';

type Contributor = {id:number; username:string; positive_score:number; negative_score:number; net_score:number; public_reports:number};

export default async function Contributors() {
  const rows = await read<Contributor[]>('contributors/');
  return <><section className="intro"><h1>Contributors</h1>
    <p>Ranked by net reputation. A first approved report earns one point. Approved penalties reduce the total.</p></section>
    {rows?.length ? <ol className="rows">{rows.map(row=><li key={row.id}>
      <div><Link className="result" href={'/contributors/'+row.id}>{row.username}</Link>
      <p>{row.public_reports} published {row.public_reports===1?'report':'reports'} · {row.positive_score} earned · {row.negative_score} penalties</p></div>
      <strong>{row.net_score} reputation</strong>
    </li>)}</ol> : <p className="notice">No contributor has earned points yet.</p>}
  </>;
}
