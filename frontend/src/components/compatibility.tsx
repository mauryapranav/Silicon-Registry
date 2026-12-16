import Link from 'next/link';
import type {FeatureSummary} from '@/lib/api';

type Group = FeatureSummary['groups'][number];
const outcomes = {
  works: {label: 'Working', tone: 'good'},
  workaround: {label: 'Works with workaround', tone: 'caution'},
  issues: {label: 'Partial support', tone: 'caution'},
  fails: {label: 'Failed in testing', tone: 'bad'},
  not_tested: {label: 'Not tested', tone: 'neutral'},
  not_present: {label: 'Hardware absent', tone: 'neutral'},
} as const;

export function featureStatus(groups: Group[]) {
  const observed = (Object.keys(outcomes) as (keyof typeof outcomes)[])
    .filter(key => groups.some(group => (group.counts[key] || 0) > 0));
  const tested = observed.filter(key => key !== 'not_tested' && key !== 'not_present');
  const supported = tested.length ? tested : observed;
  if (supported.length > 1) return {label: 'Mixed results', tone: 'caution'};
  if (supported.length === 1) return outcomes[supported[0]];
  return {label: 'No evidence', tone: 'neutral'};
}

export function featureName(feature: string) {
  const labels: Record<string, string> = {
    wifi: 'Wi-Fi', wi_fi: 'Wi-Fi', bluetooth: 'Bluetooth', graphics: 'Graphics',
    fingerprint_reader: 'Fingerprint reader', webcam: 'Webcam',
    battery_management: 'Battery management', suspend_resume: 'Suspend / resume',
  };
  const key = feature.toLowerCase();
  return Object.hasOwn(labels, key) ? labels[key] : feature.replaceAll('_', ' ');
}

function environmentName(group: Group) {
  const {distro_release, kernel} = group.environment;
  return [distro_release, kernel && 'Kernel ' + kernel].filter(Boolean).join(' · ');
}

export function Status({groups}: {groups: Group[]}) {
  const status = featureStatus(groups);
  return <span className={'evidence-status status-' + status.tone}>{status.label}</span>;
}

export function ResultEvidence({groups}: {groups: Group[]}) {
  if (!groups.length) return <Status groups={groups}/>;
  return <details className="result-evidence">
    <summary><Status groups={groups}/><span className="evidence-toggle">Evidence</span></summary>
    <ul className="evidence-list">{groups.map((group, index) => <li key={index}>
      <strong>{environmentName(group) || 'Environment not recorded'}</strong>
      {group.subject_label && <div>{group.subject_label}</div>}
      {!!group.configuration.length && <div>{group.configuration.join(' · ')}</div>}
      <div>{[group.slot, group.environment.drivers, group.environment.firmware, group.environment.session].filter(Boolean).join(' · ')}</div>
      <div>{Object.entries(group.counts).map(([key,count]) =>
        count + ' ' + (outcomes[key as keyof typeof outcomes]?.label ?? key).toLowerCase()).join(' · ')}</div>
      <div>Last tested <time dateTime={group.latest_test_date}>{group.latest_test_date}</time></div>
      {!!group.evidence?.length && <ul>{group.evidence.map((report, index) =>
        <li key={index}><Link href={'/reports/' + report.report_id}>
          Report #{report.report_id}
        </Link> · {outcomes[report.outcome as keyof typeof outcomes]?.label ?? report.outcome} · {report.tested_on}</li>)}</ul>}
      {group.contributors > (group.evidence?.length ?? 0) && <small>Showing the most recent evidence links.</small>}
    </li>)}</ul>
  </details>;
}

export function ReportCard({summary}: {summary: FeatureSummary | null}) {
  const groups = summary?.groups ?? [];
  const features = [...new Set(groups.map(group => group.feature))].sort((a, b) => featureName(a).localeCompare(featureName(b)));
  const environments = [...new Set(groups.map(environmentName).filter(Boolean))];
  return <section className="compatibility-card" aria-labelledby="report-card-title">
    <div className="titlebar">compatibility.db</div>
    <div className="compatibility-heading"><h2 id="report-card-title">Linux compatibility</h2><Link href="/scoring">How results are scored</Link></div>
    {features.length ? <>
      <p className="compatibility-context">
        {environments.length === 1 ? environments[0] : environments.length > 1 ? environments.length + ' tested Linux environments' : 'Test environment not recorded'}
        {' · Expand a result to see its evidence.'}
      </p>
      <table className="compatibility-table">
        <thead><tr><th scope="col">Feature</th><th scope="col">Result</th></tr></thead>
        <tbody>{features.map(feature => <tr key={feature}>
          <th scope="row">{featureName(feature)}</th><td><ResultEvidence groups={groups.filter(group => group.feature === feature)}/></td>
        </tr>)}</tbody>
      </table>
    </> : <p className="compatibility-context">{summary ? 'No feature results match this selection. You can submit a test below.' : 'Feature results are currently unavailable.'}</p>}
    {summary?.truncated && <p className="compatibility-context">Showing up to 1,000 recent observations. Narrow the filters to see a more specific configuration.</p>}
  </section>;
}
