import {notFound, permanentRedirect} from 'next/navigation';
import {read} from '@/lib/api';

export default async function LegacyHardware({params}: {params: Promise<{slug: string}>}) {
  const {slug} = await params;
  const row = await read<{id: number}>('catalog/legacy/machines/' + encodeURIComponent(slug) + '/');
  if (!row) notFound();
  permanentRedirect('/hardware/machine/' + row.id + '/' + encodeURIComponent(slug));
}
