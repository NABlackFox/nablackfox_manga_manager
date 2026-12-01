import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, thumbnailUrl } from '../../shared/services/api.js';
import StatusMessage from '../../shared/components/StatusMessage.jsx';

export default function BookmarksPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  useEffect(() => { api.getBookmarks().then(setItems).catch((e) => setError(e.message)).finally(() => setLoading(false)); }, []);
  if (loading || error || !items.length) return <><div className="page-heading"><h1>Bookmarks</h1></div><StatusMessage loading={loading} error={error} empty="You don't have any bookmarks yet." /></>;
  return <section><div className="page-heading"><h1>Bookmarks</h1><span className="muted">{items.length} saved</span></div><div className="manga-grid">
    {items.map((item) => <Link className="manga-card" key={`${item.author}/${item.name}`} to={`/reader?author=${encodeURIComponent(item.author)}&manga=${encodeURIComponent(item.name)}&page=${Math.max(0, (item.bookmarked?.page || 1) - 1)}`}>
      <img src={thumbnailUrl(item.author, item.name)} alt="" loading="lazy" /><span>{item.meta?.title || item.name}</span><small>{item.author} · page {item.bookmarked?.page || 1}</small>
    </Link>)}
  </div></section>;
}
