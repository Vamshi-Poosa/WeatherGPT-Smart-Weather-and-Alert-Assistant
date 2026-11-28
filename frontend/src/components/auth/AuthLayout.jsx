import { CloudSun } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function AuthLayout({ title, description, children, footer }) {
  return (
    <main className="auth-page">
      <Link to="/" className="public-brand auth-brand">
        <span className="brand-mark"><CloudSun size={21} /></span>
        <span>WeatherGPT</span>
      </Link>
      <section className="auth-card">
        <div className="auth-card-heading">
          <span className="eyebrow">WeatherGPT Account</span>
          <h1>{title}</h1>
          <p>{description}</p>
        </div>
        {children}
        <div className="auth-footer">{footer}</div>
      </section>
    </main>
  )
}
