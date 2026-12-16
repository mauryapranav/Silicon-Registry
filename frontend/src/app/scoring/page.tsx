export default function Scoring() {
  return <><section className="intro"><h1>How scoring works</h1>
    <p>Compatibility describes the evidence for a specific configuration and Linux environment. A score based on one test carries less evidence than a score from several contributors.</p></section>
    <h2>Compatibility</h2>
    <ul><li>Works out of the box: 100 points</li><li>Works with a workaround: 75 points</li>
      <li>Has issues: 50 points</li><li>Fails: 0 points</li></ul>
    <p>The score is the sum of points divided by the number of tested outcomes. Untested and absent features are excluded. Legacy ratings remain visible on older reports.</p>
    <h2>Contributor reputation</h2><p>Your first approval for each report earns one point. Approved penalties subtract points.
      Reputation is displayed separately from compatibility and cannot publish a report automatically.</p></>;
}
