import { LuStethoscope } from 'react-icons/lu'
import './AppHeader.css'

export function ClinicBrand() {
  return (
    <span className="app-brand">
      <span className="app-brand__mark" aria-hidden="true"><LuStethoscope /></span>
      <span className="app-brand__text">QueueSmart<span className="app-brand__subtitle">Campus health clinic</span></span>
    </span>
  )
}
