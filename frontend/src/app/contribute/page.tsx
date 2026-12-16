import {Editor} from './editor';
export default async function Contribute({searchParams}: {searchParams: Promise<{draft?: string; report?: string; kind?: string; id?: string; variant?:string}>}) {
  const query = await searchParams;
  const number = (value?: string) => value && /^[1-9][0-9]{0,14}$/.test(value) ? Number(value) : undefined;
  return <><section className="intro"><h1>Record a Linux hardware test</h1><p>Save a private draft and preview the exact details before submitting it for review.</p></section>
    <Editor draftId={number(query.draft)} reportId={number(query.report)} hardwareId={number(query.id)} kind={query.kind} variantId={number(query.variant)} /></>;
}
