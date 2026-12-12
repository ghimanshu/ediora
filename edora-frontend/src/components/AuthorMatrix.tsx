export const matrixMetrics = [["published", "Articles published"], ["submitted", "Articles submitted"], ["authors", "Authors on board"], ["reviewers", "Reviewers on board"], ["institutions", "Institutions"], ["countries", "Countries"], ["states", "States / provinces"]] as const;

export default function AuthorMatrix({ stats }: { stats: Record<string, number> }) {
  return <section className="author-matrix" aria-label="Author Matrix"><header><span>A community of knowledge</span><h2>Author Matrix</h2><p>The people, institutions and research shaping our journal.</p></header><div className="author-matrix-grid">{matrixMetrics.map(([key, label]) => <div key={key} className="author-matrix-stat"><strong>{new Intl.NumberFormat("en-IN").format(stats[key] ?? 0)}</strong><span>{label}</span></div>)}</div><p>Submissions include all recorded articles. Authors and institutions are counted once; location totals use available author information.</p></section>;
}
