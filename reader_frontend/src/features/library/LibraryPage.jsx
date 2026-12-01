import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, thumbnailUrl } from '../../shared/services/api.js';
import StatusMessage from '../../shared/components/StatusMessage.jsx';

export default function LibraryPage() {
  const [authors, setAuthors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [expanded, setExpanded] = useState(null);
  const [mangaByAuthor, setMangaByAuthor] = useState({});

  useEffect(() => {
    api.getLibrary().then(setAuthors).catch((e) => setError(e.message)).finally(() => setLoading(false));
  }, []);

  async function toggleAuthor(name) {
    if (expanded === name) return setExpanded(null);
    setExpanded(name);
    if (!mangaByAuthor[name]) {
      try {
        const result = await api.getAuthor(name);
        setMangaByAuthor((current) => ({ ...current, [name]: result.manga || [] }));
      } catch (e) {
        setError(e.message);
      }
    }
  }

  if (loading || error) return <StatusMessage loading={loading} error={error} />;

  return (
    <section>
      <div className="page-heading"><div><p className="eyebrow">Your collection</p><h1>Library</h1></div><span className="muted">{authors.length} authors</span></div>
      {!authors.length && <StatusMessage empty="No author folders found in the configured manga library." />}
      <div className="author-list">
        {authors.map((author) => (
          <article className="author-section" key={author.name}>
            <button className="author-toggle" onClick={() => toggleAuthor(author.name)}>
              <span className="author-avatar">{author.thumb ? <img src={thumbnailUrl(author.name)} alt="" /> : author.name.slice(0, 1).toUpperCase()}</span>
              <span className="author-name">{author.name}</span>
              <span className="muted">{author.count} manga</span>
              <span className="muted">{expanded === author.name ? '−' : '+'}</span>
            </button>
            {expanded === author.name && (
              <div className="manga-grid">
                {(mangaByAuthor[author.name] || []).map((manga) => (
                  <Link className="manga-card" key={manga.name} to={`/reader?author=${encodeURIComponent(author.name)}&manga=${encodeURIComponent(manga.name)}`}>
                    <img src={thumbnailUrl(author.name, manga.name)} alt="" loading="lazy" />
                    <span>{manga.meta?.title || manga.name}</span>
                    <small>{manga.pages} pages</small>
                  </Link>
                ))}
              </div>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
