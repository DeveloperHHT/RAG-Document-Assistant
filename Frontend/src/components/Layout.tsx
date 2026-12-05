import { BookOpenText, FolderOpen, MessageSquareText, Moon, ShieldCheck, Sun, TriangleAlert, WifiOff } from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'
import { providerLabel } from '../lib/format'
import { useTheme } from '../lib/theme'
import { useStatus } from '../lib/useStatus'

const links = [
  { to: '/', label: 'Ask', icon: MessageSquareText, end: true },
  { to: '/library', label: 'Library', icon: FolderOpen, end: false },
  { to: '/quality', label: 'Quality', icon: ShieldCheck, end: false },
]

export default function Layout() {
  const { theme, toggle } = useTheme()
  const { status, offline } = useStatus()

  return (
    <div className="shell">
      <header className="topbar">
        <NavLink to="/" className="brand" aria-label="Ask your documents, home">
          <span className="brand-mark" aria-hidden><BookOpenText size={22} /></span>
          <span className="brand-text">Ask<span>Documents</span></span>
        </NavLink>
        <nav className="nav" aria-label="Main">
          {links.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}>
              <Icon size={18} aria-hidden />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="topbar-end">
          {status && (
            <span className="pill" title={status.provider === 'local' ? 'Answers are written on this computer. No key, no network.' : `Answers are written by ${providerLabel(status.provider)}`}>
              <span className={`dot ${status.provider === 'local' ? 'ok' : 'accent'}`} /> {providerLabel(status.provider)}
            </span>
          )}
          <button className="icon-button" onClick={toggle} aria-label="Toggle theme" title="Toggle theme">
            {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
          </button>
        </div>
      </header>

      {offline && (
        <div className="banner bad" role="alert">
          <WifiOff size={18} /> Cannot reach the server. Start it with <code>python main.py serve</code>.
        </div>
      )}
      {status && status.documents === 0 && (
        <div className="banner warn" role="status">
          <TriangleAlert size={18} /> The library is empty. <NavLink to="/library">Add documents</NavLink> or load the sample documents to try it out.
        </div>
      )}

      <main className="page">
        <Outlet />
      </main>
      <footer className="footer">
        Answers come from your documents only, with sources · everything stays on this computer · v{status?.version ?? '…'}
      </footer>
    </div>
  )
}
