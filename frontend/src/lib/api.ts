import 'server-only';
import type {components} from './contract';

export type Hardware = {id: number; vendor?: string; model_name?: string; series?: string; name?: string; type?: string; driver?: string; report_count?: number; variants?: HardwareVariant[]};
export type HardwareVariant = {id:number;name:string;sku:string};
export type Page<T> = {results: T[]; count: number; next: string | null; previous: string | null};
export type Report = components['schemas']['Report'];
export async function read<T>(path: string): Promise<T | null> {
  const backend = process.env.BACKEND_URL || 'http://127.0.0.1:8000';
  const response = await fetch(new URL('/api/v1/' + path, backend), {cache: 'no-store', signal: AbortSignal.timeout(6000)});
  if (response.status === 404) return null;
  if (!response.ok) throw new Error('The registry is temporarily unavailable.');
  return response.json() as Promise<T>;
}
export function name(row: Hardware) {
  return row.name || [row.vendor, row.model_name].filter(Boolean).join(' ');
}

export type FeatureSummary = {truncated: boolean; groups: {feature: string; slot: string; subject_label:string; configuration:string[]; variant_id: number|null; component_id: number|null;
  environment: {distro_release?:string; kernel?:string; drivers?:string; firmware?:string; session?:string}; latest_test_date: string;
  counts: Record<string,number>; evidence: {report_id:number;outcome:string;tested_on:string}[]; compatibility:components['schemas']['CompatibilityScore']; contributors: number}[]};
