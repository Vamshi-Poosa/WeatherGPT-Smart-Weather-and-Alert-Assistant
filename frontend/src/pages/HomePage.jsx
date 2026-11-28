import {
  ArrowRight,
  BellRing,
  Bookmark,
  CarFront,
  CloudSun,
  Compass,
  MapPinned,
  MessageSquareText,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

const workflowSteps = [
  {
    step: '01',
    title: 'Ask in plain English',
    description:
      'Tell WeatherGPT where you are heading and when—like "Can I travel from Hyderabad to Vijayawada tomorrow at 8 AM?"',
  },
  {
    step: '02',
    title: 'Arrival-timed route forecasts',
    description:
      'Instead of checking one static city, WeatherGPT samples checkpoints along your OSRM driving route and checks hourly Open-Meteo forecasts for the exact hour you reach each segment.',
  },
  {
    step: '03',
    title: 'Deterministic risk & live map actions',
    description:
      'See a clear 0–100 weather risk score, live TomTom traffic speeds and road incidents, alternative routes, and hands-free map controls from chat.',
  },
]

const capabilities = [
  {
    title: 'AI Trip & Route Planning',
    description:
      'Conversational Gemini-powered assistant that plans OSRM routes, compares alternatives, and updates the interactive map for you.',
    icon: Sparkles,
    to: '/app/navigation',
  },
  {
    title: 'Arrival-Time Weather Risk',
    description:
      'Deterministic Python scoring across rain probability, wind speed, temperature extremes, and severe weather indicators along every segment.',
    icon: ShieldAlert,
    to: '/app',
  },
  {
    title: 'Live TomTom Traffic',
    description:
      'Inspect real-time flow speeds, congestion levels, and reported road closures or accidents right on your route map.',
    icon: CarFront,
    to: '/app',
  },
  {
    title: 'Hourly & 7-Day Forecasts',
    description:
      'Click any point on the map or search any city for current conditions, hourly trends, precipitation charts, and daily outlooks.',
    icon: CloudSun,
    to: '/app/weather',
  },
  {
    title: 'Smart Weather Alerts',
    description:
      'Set custom rain, wind, temperature, or risk thresholds monitored automatically in the background with trigger history.',
    icon: BellRing,
    to: '/app/alerts',
  },
  {
    title: 'Saved Places',
    description:
      'Bookmark frequent cities and jump back to their forecasts and map markers in a single click.',
    icon: Bookmark,
    to: '/app/saved',
  },
]

export default function HomePage() {
  const { user, isAuthenticated, logout } = useAuth()

  return (
    <main className="public-home">
      <header className="public-header">
        <Link to="/" className="public-brand">
          <span className="brand-mark"><CloudSun size={21} /></span>
          <span>WeatherGPT</span>
        </Link>
        <nav aria-label="Account navigation">
          {isAuthenticated ? (
            <>
              <span className="user-pill">{user?.name}</span>
              <Link className="auth-button primary" to="/app">Open dashboard <ArrowRight size={16} /></Link>
              <button type="button" className="auth-button quiet" onClick={logout}>Log out</button>
            </>
          ) : (
            <>
              <Link className="auth-button quiet" to="/login">Log in</Link>
              <Link className="auth-button primary" to="/register">Create account</Link>
            </>
          )}
        </nav>
      </header>

      <section className="home-hero">
        <div className="hero-copy">
          <span className="eyebrow">AI Weather &amp; Route Intelligence</span>
          <h1>Know the weather at every mile—before you drive.</h1>
          <p>
            Normal weather apps only tell you what the sky looks like right now in one spot.
            <strong> WeatherGPT</strong> combines Google Gemini AI, real driving geometry,
            arrival-timed hourly forecasts, and live traffic so you know what conditions await
            along your entire journey.
          </p>
          <div className="hero-prompt-sample">
            <MessageSquareText size={15} />
            <span>&ldquo;Can I travel from Hyderabad to Vijayawada tomorrow at 8 AM?&rdquo;</span>
          </div>
          <div className="hero-actions">
            {isAuthenticated ? (
              <Link className="auth-button primary" to="/app">Open your workspace <ArrowRight size={16} /></Link>
            ) : (
              <>
                <Link className="auth-button primary" to="/register">Start free with OTP <ArrowRight size={16} /></Link>
                <Link className="auth-button secondary" to="/login">Log in</Link>
              </>
            )}
          </div>
        </div>

        <div className="hero-map-card" aria-hidden="true">
          <div className="hero-map-lines" />
          <div className="hero-route-line" />
          <span className="hero-pin start" />
          <span className="hero-pin end" />
          <div className="hero-top-pill">
            <Compass size={14} />
            <span>275 km &bull; 4h 45m &bull; 3 checkpoints sampled</span>
          </div>
          <div className="hero-weather-card">
            <CloudSun size={18} />
            <span>Route weather risk: LOW (18/100)</span>
            <strong>28&deg;C &bull; 10% rain &bull; Traffic live</strong>
          </div>
        </div>
      </section>

      <section className="home-workflow">
        <div className="section-heading">
          <MapPinned size={18} />
          <div>
            <span>Why WeatherGPT?</span>
            <strong>From natural question to route-wide weather intelligence in seconds</strong>
          </div>
        </div>
        <div className="home-workflow-grid">
          {workflowSteps.map(({ step, title, description }) => (
            <article key={step} className="workflow-card">
              <span className="workflow-step">{step}</span>
              <h3>{title}</h3>
              <p>{description}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="home-services">
        <div className="section-heading">
          <CloudSun size={18} />
          <div>
            <span>{isAuthenticated ? 'Your workspace' : 'What you get inside'}</span>
            <strong>{isAuthenticated ? 'Jump straight into your tools' : 'Built for smarter, safer travel decisions'}</strong>
          </div>
        </div>
        <div className="home-service-grid">
          {capabilities.map(({ title, description, icon: Icon, to }) => (
            <article key={title}>
              <Icon size={20} />
              <h2>{title}</h2>
              <p>{description}</p>
              {isAuthenticated ? (
                <Link to={to}>Open service <ArrowRight size={14} /></Link>
              ) : (
                <Link to="/register">Unlock with free account <ArrowRight size={14} /></Link>
              )}
            </article>
          ))}
        </div>
      </section>
    </main>
  )
}
