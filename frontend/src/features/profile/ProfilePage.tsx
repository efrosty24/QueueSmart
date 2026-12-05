import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { PageHeader } from '../../components/PageHeader'
import { SelectField } from '../../components/SelectField'
import { TextArea } from '../../components/TextArea'
import { TextField } from '../../components/TextField'
import { useForm } from '../../hooks/useForm'
import { errorMessage } from '../../lib/api'
import { useAuth } from '../auth/AuthProvider'
import { validateFullName } from '../auth/validation'
import {
  fetchProfile,
  MAX_NOTIFY_LEAD_MINUTES,
  MIN_NOTIFY_LEAD_MINUTES,
  NOTIFY_LEAD_OPTIONS,
  updateProfile,
  type UserProfile,
} from './profileApi'
import './profile.css'

export function ProfilePage() {
  const { user, token } = useAuth()
  const [profile, setProfile] = useState<UserProfile | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let cancelled = false
    fetchProfile(token)
      .then((saved) => {
        if (!cancelled) setProfile(saved)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(errorMessage(err, 'Could not load your profile.'))
      })
    return () => { cancelled = true }
  }, [token, attempt])

  return (
    <div className="profile-page">
      <PageHeader
        title="My profile"
        description="Update your name, optional contact details, preferences and when we notify you. Your email stays linked to your sign-in account."
        actions={user?.role === 'admin' ? <Link to="/admin" className="btn btn-ghost">Admin dashboard</Link> : undefined}
      />
      {error && (
        <div className="alert alert-error" role="alert">
          <p>{error}</p>
          <button type="button" className="btn btn-ghost" onClick={() => { setError(null); setAttempt((value) => value + 1) }}>
            Try again
          </button>
        </div>
      )}
      {!profile && !error && <p role="status">Loading your profile...</p>}
      {profile && <ProfileForm key={profile.user_id} profile={profile} />}
    </div>
  )
}

type ProfileFormValues = {
  full_name: string
  contact_info: string
  preferences: string
  notify_lead_minutes: string
}

function validateNotifyLead(value: string) {
  const minutes = Number(value)
  return Number.isInteger(minutes) && minutes >= MIN_NOTIFY_LEAD_MINUTES && minutes <= MAX_NOTIFY_LEAD_MINUTES
    ? undefined
    : `Choose a heads-up time between ${MIN_NOTIFY_LEAD_MINUTES} and ${MAX_NOTIFY_LEAD_MINUTES} minutes.`
}

function validateProfile(values: ProfileFormValues) {
  return {
    full_name: validateFullName(values.full_name),
    contact_info: values.contact_info.trim().length > 100 ? 'Use at most 100 characters.' : undefined,
    preferences: values.preferences.trim().length > 1000 ? 'Use at most 1,000 characters.' : undefined,
    notify_lead_minutes: validateNotifyLead(values.notify_lead_minutes),
  }
}

// The standard choices, plus the saved value if it was set to something else through the API.
function notifyLeadOptions(saved: number) {
  const minutes = NOTIFY_LEAD_OPTIONS.includes(saved) ? NOTIFY_LEAD_OPTIONS : [...NOTIFY_LEAD_OPTIONS, saved].sort((a, b) => a - b)
  return minutes.map((value) => ({ value: String(value), label: `${value} minutes before my turn` }))
}

function ProfileForm({ profile }: { profile: UserProfile }) {
  const { token } = useAuth()
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  const { fieldProps, handleSubmit, submitting } = useForm({
    initialValues: {
      full_name: profile.full_name,
      contact_info: profile.contact_info ?? '',
      preferences: profile.preferences ?? '',
      notify_lead_minutes: String(profile.notify_lead_minutes),
    },
    validate: validateProfile,
    onSubmit: async (values) => {
      setError(null)
      setSaved(false)
      try {
        await updateProfile({ ...values, notify_lead_minutes: Number(values.notify_lead_minutes) }, token)
        setSaved(true)
      } catch (err) {
        setError(errorMessage(err, 'Could not save your profile. Please try again.'))
      }
    },
  })

  return (
    <form className="profile-form glass" onSubmit={handleSubmit} onChange={() => setSaved(false)} noValidate>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {saved && <div className="alert alert-success" role="status">Your profile has been saved.</div>}
      <TextField label="Email" type="email" value={profile.email} readOnly hint="Your email is your account username." />
      <TextField label="Full name" autoComplete="name" maxLength={100} required disabled={submitting} {...fieldProps('full_name')} />
      <TextField
        label="Contact information (optional)"
        hint="A phone number or another way to contact you."
        maxLength={100}
        disabled={submitting}
        {...fieldProps('contact_info')}
      />
      <TextArea
        label="Preferences (optional)"
        hint="For example, how you prefer to be contacted."
        rows={4}
        maxLength={1000}
        disabled={submitting}
        {...fieldProps('preferences')}
      />
      <SelectField
        label="Queue heads-up time"
        hint="How much notice you need to get to the clinic, for example the walk from the library. We'll notify you when your estimated wait reaches this time."
        options={notifyLeadOptions(profile.notify_lead_minutes)}
        disabled={submitting}
        {...fieldProps('notify_lead_minutes')}
      />
      <button type="submit" className="btn btn-primary" disabled={submitting}>
        {submitting ? 'Saving...' : 'Save profile'}
      </button>
    </form>
  )
}
