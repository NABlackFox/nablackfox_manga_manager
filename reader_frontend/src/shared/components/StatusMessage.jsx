export default function StatusMessage({ loading, error, empty = 'Nothing here yet.' }) {
  if (loading) return <p className="status">Loading…</p>;
  if (error) return <p className="status error">{error}</p>;
  return <p className="status">{empty}</p>;
}
