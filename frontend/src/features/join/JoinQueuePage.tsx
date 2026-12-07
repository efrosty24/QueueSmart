import { useRef, useState, type FormEvent } from 'react'
import { LuCircleCheck, LuInfo, LuLogOut } from 'react-icons/lu'
import { Link, useSearchParams } from 'react-router'
import { ClinicServiceCard } from '../../components/ClinicServiceCard'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { PageHeader } from '../../components/PageHeader'
import { formatMinutes } from '../../lib/format'
import { QueueStatusBadge } from '../queue/QueueStatusBadge'
import { useQueue } from '../queue/QueueProvider'
import { useServices } from '../services/useServices'
import './join.css'

export function JoinQueuePage() {
  const [params] = useSearchParams()
  const [selected, setSelected] = useState(() => params.get('service') ?? '')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [confirmLeave, setConfirmLeave] = useState(false)
  const [pendingAction, setPendingAction] = useState<'join' | 'leave' | null>(null)
  const busy = pendingAction !== null
  // State updates land on the next render, so a fast double click could submit twice.
  // This ref blocks a second join or leave until the first request finishes.
  const actionLock = useRef(false)
  const { queue, loading: queueLoading, error: queueError, joinQueue, leaveQueue } = useQueue()
  const { services, loading, error: servicesError } = useServices()
  const selectedService = services.find((service) => service.id === selected)
  const active = queue && queue.status !== 'served'
  // Already waiting in the selected service (e.g. right after joining it): nothing to warn about.
  const inSelectedQueue = Boolean(active && selectedService && queue.service.id === selectedService.id)
  // Only warn when the student picks a different service while waiting in another one.
  const blockedByOtherQueue = Boolean(active && selectedService && !inSelectedQueue)

  async function handleJoin(event: FormEvent) {
    event.preventDefault()
    setNotice('')
    if (actionLock.current) return
    if (!selectedService) { setError('Select a clinic service before joining.'); return }
    if (active) { setError(`You're already in the ${queue.service.name} queue. Leave it before joining another service.`); return }
    actionLock.current = true
    setPendingAction('join')
    const issue = await joinQueue(selectedService)
    actionLock.current = false
    setPendingAction(null)
    setError(issue ?? '')
    if (!issue) setNotice(`You joined the ${selectedService.name} queue. Your position will update automatically.`)
  }

  async function handleLeave() {
    if (actionLock.current) return
    actionLock.current = true
    setPendingAction('leave')
    setNotice('')
    const issue = await leaveQueue()
    actionLock.current = false
    setConfirmLeave(false)
    setPendingAction(null)
    setError(issue ?? '')
    if (!issue) setNotice('You left the queue. This visit is saved to Visit history, and you can join another service.')
  }

  return (
    <>
      <PageHeader title="Join a clinic queue" description="Select the service you need, review the estimated wait and confirm when you're ready to join." />
      {notice && <div className="alert alert-success join-notice" role="status"><LuCircleCheck aria-hidden="true" /><span>{notice} {active && <Link to="/queue">View my queue</Link>}</span></div>}
      {error && <p id="join-error" className="alert alert-error" role="alert">{error}</p>}
      {loading && <p role="status">Loading services…</p>}
      {servicesError && <p className="alert alert-error" role="alert">{servicesError}</p>}
      {!loading && !servicesError && services.length === 0 && <p>No clinic services are available yet.</p>}
      <div className="join-layout">
        <section className="join-panel glass" aria-labelledby="join-service-title">
          <h2 id="join-service-title">Which service do you need?</h2>
          <p className="join-muted">Review the details below before joining. You can hold a place in one queue at a time.</p>
          <form className="join-form" onSubmit={handleJoin} noValidate>
            <div className="join-field">
              <label htmlFor="clinic-service">Clinic service <span className="join-muted">(required)</span></label>
              <select id="clinic-service" value={selected} required disabled={loading || Boolean(servicesError) || busy} aria-invalid={Boolean(error && !selectedService)}
                aria-describedby={error ? 'join-error' : 'join-service-help'}
                onChange={(event) => { setSelected(event.target.value); setError(''); setNotice('') }}>
                <option value="">Select a service</option>
                {services.map((service) => (
                  <option key={service.id} value={service.id} disabled={service.status !== 'open'}>
                    {service.name}{service.status === 'open' ? '' : ' — closed'}
                  </option>
                ))}
              </select>
              <p id="join-service-help" className="join-muted">Only open queues can be joined. Choosing a service does not join its queue yet.</p>
            </div>
            {selectedService && <ClinicServiceCard service={selectedService} />}
            <p className="join-estimate-note"><LuInfo aria-hidden="true" /><span>Wait estimates use the current line and recent wait history when available. They can change as the queue moves.</span></p>
            {blockedByOtherQueue && queue && (
              <div className="alert alert-warning join-active-warning" role="status">
                <span>You're already in the <strong>{queue.service.name}</strong> queue. Leave your current queue before joining another.</span>
                <button type="button" className="btn btn-danger-hover" disabled={busy} onClick={() => setConfirmLeave(true)}>
                  <LuLogOut aria-hidden="true" /> Leave current queue
                </button>
              </div>
            )}
            <button className="btn btn-primary" type="submit" disabled={busy || Boolean(active) || loading || queueLoading || Boolean(queueError) || Boolean(servicesError) || selectedService?.status !== 'open'}>
              {pendingAction === 'join' ? 'Joining queue…' : inSelectedQueue ? `You're in the ${selectedService?.name} queue` : selectedService ? `Join ${selectedService.name} queue` : 'Select a service to join'}
            </button>
          </form>
        </section>

        <section className="join-panel glass" aria-labelledby="join-current-title">
          <div className="join-panel__heading">
            <h2 id="join-current-title">My current queue</h2>
            {queue && <QueueStatusBadge status={queue.status} />}
          </div>
          {queueLoading && <p className="join-muted" role="status">Checking your current queue…</p>}
          {queueError && <p className="alert alert-error" role="alert">{queueError}</p>}
          {queue ? (
            <>
              <h3>{queue.service.name}</h3>
              <p className="join-muted">Ticket {queue.ticket}</p>
              {active ? (
                <>
                  <dl className="join-stats">
                    <div><dt>Position</dt><dd>#{queue.position}</dd></div>
                    <div><dt>Estimated wait</dt><dd>{queue.peopleAhead === 0 ? "You're next" : `~${formatMinutes(queue.estimatedWaitMinutes)}`}</dd></div>
                  </dl>
                  <p className="join-muted" aria-live="polite">{queue.updates[0].message}</p>
                  <Link to="/queue" className="btn btn-primary">Track my place in line</Link>
                  <button type="button" className="btn btn-danger-hover" disabled={busy} onClick={() => setConfirmLeave(true)}>
                    <LuLogOut aria-hidden="true" /> {pendingAction === 'leave' ? 'Leaving queue…' : 'Leave this queue'}
                  </button>
                </>
              ) : <p>Your visit is complete and saved to <Link to="/history">History</Link>. You can join another service.</p>}
            </>
          ) : !queueLoading && !queueError ? <><p className="join-empty-title">No active queue</p><p className="join-muted">Once you join, your ticket, place in line and estimated wait will appear here.</p></> : null}
        </section>
      </div>
      <ConfirmDialog open={confirmLeave} title="Leave this queue?" tone="danger" confirmLabel="Leave queue" pending={pendingAction === 'leave'}
        message={`You'll give up your place in the ${queue?.service.name ?? 'clinic'} queue. You can rejoin at the end of the line.`}
        onConfirm={handleLeave} onCancel={() => setConfirmLeave(false)} />
    </>
  )
}
