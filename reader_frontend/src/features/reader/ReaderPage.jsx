import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api, imageUrl } from '../../shared/services/api.js';
import StatusMessage from '../../shared/components/StatusMessage.jsx';

export default function ReaderPage() {
  const [params] = useSearchParams();
  const author = params.get('author') || '';
  const manga = params.get('manga') || '';
  const requestedPage = Math.max(0, Number(params.get('page') || 0));
  const [data, setData] = useState(null);
  const [page, setPage] = useState(requestedPage);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!author || !manga) { setError('Choose a manga from the library first.'); return; }
    api.getManga(author, manga).then((result) => {
      setData(result);
      const saved = result.progress?.index;
      setPage(params.has('page') ? requestedPage : (Number.isInteger(saved) ? saved : 0));
    }).catch((e) => setError(e.message));
  }, [author, manga]);

  useEffect(() => {
    if (!data || !data.pages?.length) return;
    const timer = window.setTimeout(() => api.saveProgress(author, manga, page, 0).catch(() => {}), 500);
    return () => window.clearTimeout(timer);
  }, [data, author, manga, page]);

  if (error || !data) return <StatusMessage loading={!error} error={error} />;
  const last = data.pages.length - 1;
  return <section className="reader-page">
    <div className="reader-toolbar"><strong>{data.meta?.title || data.title}</strong><span>{page + 1} / {data.pages.length}</span><div><button disabled={page <= 0} onClick={() => setPage((p) => Math.max(0, p - 1))}>Previous</button><button disabled={page >= last} onClick={() => setPage((p) => Math.min(last, p + 1))}>Next</button></div></div>
    <img className="reader-image" src={imageUrl(author, manga, page)} alt={`Page ${page + 1}`} onClick={(e) => setPage((p) => e.clientX < window.innerWidth / 2 ? Math.max(0, p - 1) : Math.min(last, p + 1))} />
  </section>;
}
