import Link from 'next/link';
import {notFound} from 'next/navigation';
import {read} from '@/lib/api';

type Profile = {id:number; username:string; bio:string; positive_score:number; negative_score:number; net_score:number;
  public_reports:number; reports:{id:number;title:string}[]};
export default async function ProfilePage({params}: {params:Promise<{id:string}>}) {
  const {id} = await params;
  if (!/^[1-9][0-9]{0,14}$/.test(id)) notFound();
  const profile = await read<Profile>('contributors/'+id+'/');
  if (!profile) notFound();
  return <><section className="intro"><Link href="/contributors">Contributors</Link><h1>{profile.username}</h1>
    {profile.bio && <p className="prose">{profile.bio}</p>}
    <p><strong>{profile.net_score}</strong> reputation · {profile.positive_score} earned · {profile.negative_score} penalties</p>
    </section><h2>Published reports ({profile.public_reports})</h2>
    {profile.reports.length ? <ul className="rows">{profile.reports.map(row=><li key={row.id}>
      <Link href={'/reports/'+row.id}>{row.title}</Link></li>)}</ul> : <p>No published reports.</p>}
  </>;
}
