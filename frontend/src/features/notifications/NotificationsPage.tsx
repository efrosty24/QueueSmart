import { PageHeader } from '../../components/PageHeader'
import { NotificationsPanel } from './NotificationsPanel'

export function NotificationsPage() {
  return (
    <>
      <PageHeader
        title="Notifications"
        description="Read updates about your clinic visit, newest first. Mark messages as read to keep track of what you've seen."
      />
      <NotificationsPanel />
    </>
  )
}
