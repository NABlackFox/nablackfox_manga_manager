async function request(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Request failed (${response.status})`);
  }
  if (response.status === 204) return null;
  return response.json();
}

export const api = {
  getLibrary: () => request('/api/library'),
  getAuthor: (author) => request(`/api/author?a=${encodeURIComponent(author)}`),
  getBookmarks: () => request('/api/bookmarks'),
  getFavorites: () => request('/api/favorites'),
  getManga: (author, manga) => request(`/api/manga?a=${encodeURIComponent(author)}&m=${encodeURIComponent(manga)}`),
  saveProgress: (author, manga, index, fraction = 0) => request(
    `/api/progress?a=${encodeURIComponent(author)}&m=${encodeURIComponent(manga)}`,
    { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ index, fraction }) },
  ),
};

export function imageUrl(author, manga, index) {
  return `/img?a=${encodeURIComponent(author)}&m=${encodeURIComponent(manga)}&i=${index}`;
}

export function thumbnailUrl(author, manga) {
  return `/thumb?a=${encodeURIComponent(author)}${manga ? `&m=${encodeURIComponent(manga)}` : ''}`;
}
