import type { ReactNode } from 'react'
import './ClinicPhotoBanner.css'

type ClinicPhotoBannerProps = {
  audience: 'student' | 'staff'
  title: string
  description: string
  actions?: ReactNode
}

export function ClinicPhotoBanner({ audience, title, description, actions }: ClinicPhotoBannerProps) {
  return (
    <section className={`clinic-photo-banner clinic-photo-banner--${audience}`}>
      <img className="clinic-photo-banner__image" src={audience === 'student' ? '/images/clinic-consultation.jpg' : '/images/clinic-care.jpg'} alt="" width="1400" height="935" decoding="async" />
      <div className="clinic-photo-banner__content">
        <p className="clinic-photo-banner__eyebrow">{audience === 'student' ? 'Your campus. Your care.' : 'Campus clinic · Staff workspace'}</p>
        <h1>{title}</h1>
        <p className="clinic-photo-banner__description">{description}</p>
        {actions && <div className="clinic-photo-banner__actions">{actions}</div>}
      </div>
    </section>
  )
}
