import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, thumbnailUrl } from '../../shared/services/api.js';
import StatusMessage from '../../shared/components/StatusMessage.jsx';

export default function FavoritesPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  useEffect(() => { api.getFavorites().then(setItems).catch((e) => setError(e.message)).finally(() => setLoading(false)); }, []);
  if (loading || error || !items.length) return <><div className="page-heading"><h1>Favorites</h1></div><StatusMessage loading={loading} error={error} empty="You haven't favorited any manga yet." /></>;
  return <section><div className="page-heading"><h1>Favorites</h1><span className="muted">{items.length} saved</span></div><div className="manga-grid">
    {items.map((item) => <Link className="manga-card" key={`${item.author}/${item.name}`} to={`/reader?author=${encodeURIComponent(item.author)}&manga=${encodeURIComponent(item.name)}`}>
      <img src={thumbnailUrl(item.author, item.name)} alt="" loading="lazy" /><span>{item.meta?.title || item.name}</span><small>{item.author} · {item.pages} pages</small>
    </Link>)}
  </div></section>;
}
