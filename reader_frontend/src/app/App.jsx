import { Navigate, Route, Routes } from 'react-router-dom';
import AppLayout from '../shared/components/AppLayout.jsx';
import LibraryPage from '../features/library/LibraryPage.jsx';
import BookmarksPage from '../features/bookmarks/BookmarksPage.jsx';
import FavoritesPage from '../features/favorites/FavoritesPage.jsx';
import ReaderPage from '../features/reader/ReaderPage.jsx';

export default function App() {
  return (
    <AppLayout>
      <Routes>
        <Route path="/" element={<LibraryPage />} />
        <Route path="/bookmarks" element={<BookmarksPage />} />
        <Route path="/favorites" element={<FavoritesPage />} />
        <Route path="/reader" element={<ReaderPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppLayout>
  );
}
