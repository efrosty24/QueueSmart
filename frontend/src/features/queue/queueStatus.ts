import type { QueueEntryResponse, QueueEventKind } from './queueApi'

export type QueueStatus = 'waiting' | 'almost-ready' | 'served'

export const CLINIC_LOCATION = 'Campus Health Center, front desk'

export const statusLabels: Record<QueueStatus, string> = {
  waiting: 'Waiting',
  'almost-ready': 'Almost ready',
  served: 'Served',
}

export type QueueUpdate = {
  id: number
  kind: QueueEventKind
  message: string
  at: number
}

export type QueueState = {
  id: string
  ticket: string
  location: string
  service: { id: string; name: string; expectedMinutes: number }
  joinedAt: number
  position: number | null
  peopleAhead: number
  estimatedWaitMinutes: number
  status: QueueStatus
  // Newest first.
  updates: QueueUpdate[]
}

// "Almost ready" means the patient has been told to head to the clinic: the backend sends
// that notification when their estimated wait reaches their own heads-up time (smart
// notification timing), so the badge, callout and progress steps always match it.
export function statusForEntry(entry: Pick<QueueEntryResponse, 'status' | 'headsUpSent'>): QueueStatus {
  if (entry.status === 'served') return 'served'
  return entry.headsUpSent ? 'almost-ready' : 'waiting'
}

// Shapes the backend's queue entry for the patient screens.
export function toQueueState(entry: QueueEntryResponse): QueueState {
  return {
    id: entry.id,
    ticket: entry.ticket,
    location: CLINIC_LOCATION,
    service: { id: entry.serviceId, name: entry.serviceName, expectedMinutes: entry.expectedDurationMinutes },
    joinedAt: Date.parse(entry.joinedAt),
    position: entry.position,
    peopleAhead: entry.peopleAhead,
    estimatedWaitMinutes: entry.estimatedWaitMinutes,
    status: statusForEntry(entry),
    updates: entry.updates.map((update) => ({ ...update, at: Date.parse(update.at) })),
  }
}
