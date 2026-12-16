import Link from 'next/link';
import {notFound} from 'next/navigation';
import {read} from '@/lib/api';
import type {Group} from '@/lib/groups';
import {Thread} from './thread';

export default async function GroupPage({params}: {params:Promise<{id:string}>}) {
  const {id} = await params;
  if (!/^[1-9][0-9]{0,14}$/.test(id)) notFound();
  const group = await read<Group>('help-groups/'+id+'/');
  if (!group) notFound();
  return <><section className="intro"><Link href="/groups">Support groups</Link><h1>{group.title}</h1>
    <p>{group.component.name} · {group.distribution}</p>
    <p className="prose">{group.description}</p></section>
    <Thread group={group}/></>;
}
