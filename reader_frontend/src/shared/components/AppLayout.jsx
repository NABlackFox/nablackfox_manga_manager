import { NavLink } from 'react-router-dom';

const links = [
  { to: '/', label: 'Library', end: true },
  { to: '/bookmarks', label: 'Bookmarks' },
  { to: '/favorites', label: 'Favorites' },
];

export default function AppLayout({ children }) {
  return (
    <div className="app-shell">
      <header className="topbar">
        <NavLink className="brand" to="/">Manga Reader</NavLink>
        <nav aria-label="Main navigation">
          {links.map((link) => (
            <NavLink key={link.to} to={link.to} end={link.end}>{link.label}</NavLink>
          ))}
        </nav>
      </header>
      <main className="main-content">{children}</main>
    </div>
  );
}
