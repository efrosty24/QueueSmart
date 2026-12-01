import type { ReactNode } from 'react'
import { ThemeToggle } from './ThemeToggle'
import { ClinicBrand } from './ClinicBrand'
import './AppHeader.css'

// Top bar shared by every page: brand on the left, theme switch plus any extra actions on the right.
export function AppHeader({ actions }: { actions?: ReactNode }) {
  return (
    <header className="app-header">
      <ClinicBrand />
      <div className="app-header__actions">
        <ThemeToggle />
        {actions}
      </div>
    </header>
  )
}
