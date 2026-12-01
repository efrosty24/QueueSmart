import type { ReactNode } from 'react'
import { AppHeader } from '../../components/AppHeader'
import './auth.css'

type AuthLayoutProps = {
  title: string
  subtitle: string
  children: ReactNode
  footer: ReactNode
}

export function AuthLayout({ title, subtitle, children, footer }: AuthLayoutProps) {
  return (
    <div className="auth-page">
      <AppHeader />

      <main className="auth-page__main">
        <section className="auth-intro" aria-labelledby="clinic-intro-title">
          <img className="auth-intro__photo" src="/images/clinic-conversation.jpg" alt="" width="1200" height="800" fetchPriority="high" />
          <div className="auth-intro__content">
          <p className="auth-intro__eyebrow">Student health services</p>
          <h2 id="clinic-intro-title">Campus care, without the uncertainty.</h2>
          <p className="auth-intro__description">Find a clinic service, join its queue and know when to head in. Your visit information stays together in one place.</p>
          <p className="auth-intro__staff">Clinic staff can sign in with their administrator account.</p>
          </div>
        </section>
        <section className="auth-card glass" aria-labelledby="auth-title">
          <div className="auth-card__heading">
            <h1 id="auth-title">{title}</h1>
            <p>{subtitle}</p>
          </div>
          {children}
          <p className="auth-card__footer">{footer}</p>
        </section>
      </main>
    </div>
  )
}
