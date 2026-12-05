import { apiRequest } from '../../lib/api'

export type UserProfile = {
  user_id: string
  email: string
  full_name: string
  contact_info: string | null
  preferences: string | null
  // Smart notification timing: minutes of notice before the patient's turn (1-60).
  notify_lead_minutes: number
}

export type ProfileValues = {
  full_name: string
  contact_info: string
  preferences: string
  notify_lead_minutes: number
}

export const NOTIFY_LEAD_OPTIONS = [5, 10, 15, 20, 30]
export const MIN_NOTIFY_LEAD_MINUTES = 1
export const MAX_NOTIFY_LEAD_MINUTES = 60

export function fetchProfile(token: string | null): Promise<UserProfile> {
  return apiRequest<UserProfile>('/auth/profile', { token })
}

export function updateProfile(values: ProfileValues, token: string | null): Promise<UserProfile> {
  return apiRequest<UserProfile>('/auth/profile', { method: 'PUT', body: values, token })
}
