import { LuBell, LuClock, LuListOrdered, LuPlus, LuStethoscope, LuTicket, LuUsers } from 'react-icons/lu'
import { Link } from 'react-router'
import { ClinicServiceCard } from '../../components/ClinicServiceCard'
import { ClinicPhotoBanner } from '../../components/ClinicPhotoBanner'
import { ServiceIcon } from '../../components/ServiceIcon'
import { formatDate, formatMinutes } from '../../lib/format'
import { useHistory } from '../history/useHistory'
import { OutcomeBadge } from '../history/OutcomeBadge'
import { NotificationsPanel } from '../notifications/NotificationsPanel'
import { useQueue } from '../queue/QueueProvider'
import { QueueStatusBadge } from '../queue/QueueStatusBadge'
import { useServices } from '../services/useServices'
import './dashboard.css'

const RECENT_VISIT_COUNT = 3

// Landing page after sign-in: current queue, recent visits, and notifications.
export function DashboardPage() {
  const { queue, loading: queueLoading, error: queueError } = useQueue()
  const { services, loading, error } = useServices()
  const { visits, loading: historyLoading, error: historyError } = useHistory()
  const recentVisits = visits.slice(0, RECENT_VISIT_COUNT)

  return (
    <>
      <ClinicPhotoBanner audience="student" title="Your clinic visit, made easier." description="Choose a clinic service, check your place in line and keep track of your visits."
        actions={queue && queue.status !== 'served'
          ? <Link to="/queue" className="btn btn-primary"><LuListOrdered aria-hidden="true" /> View my queue</Link>
          : <Link to="/join-queue" className="btn btn-primary"><LuPlus aria-hidden="true" /> Find a clinic service</Link>} />

      <section className="visit-guide glass" aria-labelledby="visit-guide-title">
        <div className="visit-guide__heading"><h2 id="visit-guide-title">Your clinic visit in 3 steps</h2><span>From choosing a service to knowing when to head in.</span></div>
        <ol className="visit-guide__steps">
          <li><span className="visit-guide__icon"><LuStethoscope aria-hidden="true" /><span>1</span></span><div><strong>Choose a service</strong><p>Browse clinic services and compare their estimated waits.</p><a href="#clinic-services">Browse services</a></div></li>
          <li><span className="visit-guide__icon"><LuTicket aria-hidden="true" /><span>2</span></span><div><strong>Join its queue</strong><p>Confirm your service to get a ticket and a place in line.</p><Link to="/join-queue">Review a service</Link></div></li>
          <li><span className="visit-guide__icon"><LuBell aria-hidden="true" /><span>3</span></span><div><strong>Follow your turn</strong><p>Check My queue. We'll notify you when your turn is close.</p><Link to="/queue">Check my queue</Link></div></li>
        </ol>
      </section>

      <div className="dashboard-grid">
        <section
          className="dashboard-card glass"
          aria-labelledby="dashboard-queue-title"
        >
          <div className="dashboard-card__header">
            <h2 id="dashboard-queue-title">My current queue</h2>
            {queue && <QueueStatusBadge status={queue.status} />}
          </div>

          {queueLoading && <p className="dashboard-muted" role="status">Checking your current queue…</p>}
          {queueError && <p className="alert alert-error" role="alert">{queueError}</p>}
          {queue ? <>
          <div className="dashboard-queue__service">
            <span className="dashboard-icon">
              <ServiceIcon serviceId={queue.service.id} />
            </span>
            <div>
              <p className="dashboard-queue__name">{queue.service.name}</p>
              <p className="dashboard-muted">Ticket {queue.ticket}</p>
            </div>
          </div>

          {queue.status === 'served' ? (
            <p className="dashboard-muted">
              You've been served. Thanks for visiting!
            </p>
          ) : (
            <dl className="dashboard-queue__stats">
              <div>
                <dt>Position</dt>
                <dd className="dashboard-queue__position">
                  #{queue.position}
                </dd>
              </div>

              <div>
                <dt>
                  <LuClock aria-hidden="true" /> Estimated wait
                </dt>
                <dd>
                  {queue.peopleAhead === 0
                    ? "You're next"
                    : `~${formatMinutes(queue.estimatedWaitMinutes)}`}
                </dd>
              </div>

              <div>
                <dt>
                  <LuUsers aria-hidden="true" /> Students ahead
                </dt>
                <dd>{queue.peopleAhead}</dd>
              </div>
            </dl>
          )}

          <Link to="/queue" className="dashboard-link">
            View my queue details
          </Link>
          </> : !queueLoading && !queueError ? <>
            <div className="dashboard-empty"><span className="dashboard-icon"><LuStethoscope aria-hidden="true" /></span><div>
              <p className="dashboard-empty-title">No active queue</p>
              <p className="dashboard-muted">Choose a service to review the wait. You'll join only after confirming your selection.</p>
            </div></div>
            <a href="#clinic-services" className="dashboard-link">Browse clinic services</a>
          </> : null}
        </section>

        <NotificationsPanel preview />

        <section className="dashboard-services" id="clinic-services" aria-labelledby="dashboard-services-title">
          <div className="dashboard-section-heading">
            <div><h2 id="dashboard-services-title">Clinic services</h2><p className="dashboard-muted">Select a service to review its wait time before joining.</p></div>
            {!loading && !error && <span className="badge badge-success">{services.filter((service) => service.status === 'open').length} queues open</span>}
          </div>
          {loading && <p role="status">Loading services…</p>}
          {error && <p className="alert alert-error" role="alert">{error}</p>}
          {!loading && !error && services.length === 0 && <p>No clinic services are available yet.</p>}
          <div className="dashboard-service-grid">
            {services.map((service) => (
              <ClinicServiceCard key={service.id} service={service}>
                {service.status === 'open'
                  ? <Link className="btn btn-secondary btn-block" aria-label={`Review ${service.name} and its wait time`} to={`/join-queue?service=${service.id}`}>Review service</Link>
                  : <p className="dashboard-muted">This service isn't accepting queue entries right now.</p>}
              </ClinicServiceCard>
            ))}
          </div>
        </section>

        <section className="dashboard-card dashboard-recent glass" aria-labelledby="dashboard-history-title">
          <div className="dashboard-card__header">
            <h2 id="dashboard-history-title">Recent visits</h2>
          </div>

          <ul className="dashboard-visits">
            {recentVisits.map((visit) => (
              <li key={visit.id} className="dashboard-visit">
                <span className="dashboard-icon dashboard-icon--small">
                  <ServiceIcon serviceId={visit.serviceId} />
                </span>

                <span className="dashboard-visit__text">
                  <span className="dashboard-visit__name">
                    {visit.serviceName}
                  </span>
                  <span className="dashboard-muted">
                    {formatDate(new Date(visit.joinedAt))}
                  </span>
                </span>

                <OutcomeBadge outcome={visit.outcome} />
              </li>
            ))}
          </ul>
          {historyLoading && <p className="dashboard-muted" role="status">Loading recent visits…</p>}
          {historyError && <p className="alert alert-error" role="alert">{historyError}</p>}
          {!historyLoading && !historyError && recentVisits.length === 0 &&
            <p className="dashboard-muted">No past visits yet. Completed visits and queues you leave will appear here.</p>}

          <Link to="/history" className="dashboard-link">
            View all past visits
          </Link>
        </section>

      </div>
    </>
  )
}
