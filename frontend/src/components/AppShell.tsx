import { useEffect, useRef, useState } from 'react'
import { LuBell, LuHistory, LuLayoutDashboard, LuListOrdered, LuLogOut, LuMenu, LuPlus, LuUser, LuX } from 'react-icons/lu'
import { NavLink, Outlet, useNavigate } from 'react-router'
import { useAuth } from '../features/auth/AuthProvider'
import { ConfirmDialog } from './ConfirmDialog'
import { ThemeToggle } from './ThemeToggle'
import { ClinicBrand } from './ClinicBrand'
import { useNotifications } from '../features/notifications/NotificationsProvider'
// Brand styles (.app-brand) are shared with the signed-out header.
import './AppHeader.css'
import './AppShell.css'

const navItems = [
  { to: '/dashboard', label: 'Clinic overview', description: 'Services and your latest updates', icon: LuLayoutDashboard },
  { to: '/join-queue', label: 'Join a queue', description: 'Choose a service and see the wait', icon: LuPlus },
  { to: '/queue', label: 'My queue', description: 'Check your place in line', icon: LuListOrdered },
  { to: '/history', label: 'Visit history', description: 'Review your past clinic queues', icon: LuHistory },
  { to: '/notifications', label: 'Notifications', description: 'Read updates about your visit', icon: LuBell },
  { to: '/profile', label: 'My profile', description: 'Manage your details', icon: LuUser },
]

// Layout for every signed-in page: sidebar on the left, page content on the right.
// Below 900px the sidebar becomes a slide-in drawer opened from the top bar.
export function AppShell() {
  const { user, signOut } = useAuth()
  const { unreadCount } = useNotifications()
  const navigate = useNavigate()
  const [navOpen, setNavOpen] = useState(false)
  const [confirmSignOut, setConfirmSignOut] = useState(false)
  const closeButtonRef = useRef<HTMLButtonElement>(null)
  const menuButtonRef = useRef<HTMLButtonElement>(null)
  const sidebarRef = useRef<HTMLElement>(null)

  useEffect(() => {
    if (!navOpen) return
    closeButtonRef.current?.focus()
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setNavOpen(false)
        window.requestAnimationFrame(() => menuButtonRef.current?.focus())
      }
      if (event.key === 'Tab') {
        const elements = sidebarRef.current?.querySelectorAll<HTMLElement>('button:not(:disabled), a[href], input:not(:disabled)')
        if (!elements?.length) return
        const first = elements[0]
        const last = elements[elements.length - 1]
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus() }
        if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus() }
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [navOpen])

  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 901px)')
    const onResize = () => { if (desktop.matches) setNavOpen(false) }
    desktop.addEventListener('change', onResize)
    return () => desktop.removeEventListener('change', onResize)
  }, [])

  const handleSignOut = () => {
    setConfirmSignOut(false)
    signOut()
    navigate('/login', { replace: true })
  }

  return (
    <div className="app-shell">
      <a href="#main-content" className="skip-link">Skip to content</a>
      <header className="app-shell__topbar glass" inert={navOpen}>
        <button
          ref={menuButtonRef}
          type="button"
          className="icon-button"
          onClick={() => setNavOpen(true)}
          aria-label="Open menu"
          aria-expanded={navOpen}
          aria-controls="app-sidebar"
        >
          <LuMenu aria-hidden="true" />
        </button>
        <ClinicBrand />
      </header>

      <aside ref={sidebarRef} id="app-sidebar" className={`sidebar glass${navOpen ? ' is-open' : ''}`} role={navOpen ? 'dialog' : undefined} aria-modal={navOpen || undefined} aria-label="Clinic navigation">
        <div className="sidebar__top">
          <ClinicBrand />
          <button
            ref={closeButtonRef}
            type="button"
            className="icon-button sidebar__close"
            onClick={() => { setNavOpen(false); window.requestAnimationFrame(() => menuButtonRef.current?.focus()) }}
            aria-label="Close menu"
          >
            <LuX aria-hidden="true" />
          </button>
        </div>

        <nav className="sidebar__nav" aria-label="Student navigation">
          <p className="sidebar__section-label">Student portal</p>
          <ul>
            {navItems.map(({ to, label, description, icon: Icon }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  className="sidebar__link"
                  onClick={() => { setNavOpen(false); window.requestAnimationFrame(() => document.getElementById('main-content')?.focus()) }}
                >
                  <Icon aria-hidden="true" className="sidebar__link-icon" />
                  <span className="sidebar__link-text"><span>{label}</span><span className="sidebar__link-description">{description}</span></span>

                  {to === '/notifications' && unreadCount > 0 && (
                    <span className="badge badge-primary sidebar__notification-count">
                      {unreadCount}
                      <span className="visually-hidden"> unread notifications</span>
                    </span>
                  )}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        <div className="sidebar__footer">
          <ThemeToggle />
          {user && (
            <p className="sidebar__user" title={user.email}>
              <span className="sidebar__user-label">Signed in as</span>
              <span className="sidebar__user-email">{user.email}</span>
            </p>
          )}
          <button
            type="button"
            className="btn btn-pill btn-danger-hover sidebar__signout"
            onClick={() => setConfirmSignOut(true)}
          >
            <LuLogOut aria-hidden="true" />
            Sign out
          </button>
        </div>
      </aside>

      {navOpen && <div className="app-shell__backdrop" onClick={() => { setNavOpen(false); window.requestAnimationFrame(() => menuButtonRef.current?.focus()) }} aria-hidden="true" />}

      <main className="app-shell__main" id="main-content" tabIndex={-1} inert={navOpen}>
        <div className="portal-context"><span>Student health services</span><span>Campus clinic / Student portal</span></div>
        <Outlet />
      </main>

      <ConfirmDialog
        open={confirmSignOut}
        tone="danger"
        icon={<LuLogOut aria-hidden="true" />}
        title="Sign out?"
        message="You'll need to sign in again to check your place in line."
        confirmLabel="Sign out"
        onConfirm={handleSignOut}
        onCancel={() => setConfirmSignOut(false)}
      />
    </div>
  )
}
