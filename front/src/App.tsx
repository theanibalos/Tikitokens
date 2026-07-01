import { Outlet, NavLink } from 'react-router-dom'
import { useSSE } from './hooks/useSSE'

const NAV = [
  { to: '/',         label: 'Resumen',   end: true },
  { to: '/projects', label: 'Proyectos', end: false },
  { to: '/sessions', label: 'Sesiones',  end: false },
  { to: '/models',   label: 'Modelos',   end: false },
]

export function App() {
  useSSE()

  const navCls = ({ isActive }: { isActive: boolean }) =>
    `px-3 py-1.5 text-sm rounded transition-colors ${
      isActive
        ? 'bg-accent/20 text-accent'
        : 'text-text-secondary hover:text-text-primary'
    }`

  return (
    <div className="min-h-screen bg-bg-base text-text-primary">
      <header className="border-b border-border bg-bg-surface sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 h-12 flex items-center gap-6">
          <span className="font-semibold text-text-primary tracking-tight">tikitokens</span>
          <nav className="flex gap-1">
            {NAV.map(({ to, label, end }) => (
              <NavLink key={to} to={to} end={end} className={navCls}>{label}</NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="max-w-7xl mx-auto px-4 py-6">
        <Outlet />
      </main>
    </div>
  )
}
