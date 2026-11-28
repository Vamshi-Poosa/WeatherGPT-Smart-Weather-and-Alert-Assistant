import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { LoaderCircle, LogIn, ShieldCheck } from 'lucide-react'
import AuthLayout from '../components/auth/AuthLayout'
import { useAuth } from '../context/AuthContext'

export default function LoginPage() {
  const { login, verifyOtp, resendOtp } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [needsOtp, setNeedsOtp] = useState(false)
  const [otpCode, setOtpCode] = useState('')
  const [statusMessage, setStatusMessage] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  const redirectTo = location.state?.from?.startsWith('/app') ? location.state.from : '/app'

  async function submit(event) {
    event.preventDefault()
    setError('')
    setStatusMessage('')
    setIsSubmitting(true)

    try {
      await login({ email: email.trim(), password })
      navigate(redirectTo, { replace: true })
    } catch (requestError) {
      if (requestError?.code === 'EMAIL_NOT_VERIFIED') {
        setNeedsOtp(true)
        try {
          const otpData = await resendOtp({ email: email.trim() })
          if (otpData?.email_sent) {
            setStatusMessage(`Your email is not verified yet. A fresh OTP was sent to ${email.trim()}.`)
          } else if (otpData?.dev_otp) {
            setStatusMessage(`Email verification required. Development OTP: ${otpData.dev_otp}`)
          } else {
            setStatusMessage('Please enter the 6-digit OTP to verify your email.')
          }
        } catch {
          setError(requestError.message)
        }
      } else {
        setError(requestError?.message || 'Unable to log in. Please check your credentials.')
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  async function submitOtp(event) {
    event.preventDefault()
    setError('')
    setIsSubmitting(true)
    try {
      await verifyOtp({ email: email.trim(), code: otpCode.trim() })
      navigate(redirectTo, { replace: true })
    } catch (requestError) {
      setError(requestError?.message || 'Invalid or expired OTP code.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title={needsOtp ? 'Verify your email' : 'Welcome back'}
      description={
        needsOtp
          ? `Complete verification for ${email.trim()} to continue.`
          : 'Log in to access your WeatherGPT services.'
      }
      footer={<>New to WeatherGPT? <Link to="/register">Create an account</Link></>}
    >
      {needsOtp ? (
        <form className="auth-form" onSubmit={submitOtp}>
          {statusMessage && <p className="auth-success" role="status">{statusMessage}</p>}
          <label>
            6-digit OTP code
            <input
              name="otpCode"
              inputMode="numeric"
              required
              maxLength={6}
              value={otpCode}
              onChange={(event) => setOtpCode(event.target.value)}
              placeholder="Enter 6-digit OTP"
            />
          </label>
          {error && <p className="auth-error" role="alert">{error}</p>}
          <button className="auth-button primary full-width" type="submit" disabled={isSubmitting}>
            {isSubmitting ? <LoaderCircle className="spin" size={16} /> : <ShieldCheck size={16} />}
            {isSubmitting ? 'Verifying...' : 'Verify OTP & Log in'}
          </button>
        </form>
      ) : (
        <form className="auth-form" onSubmit={submit}>
          <label>
            Email address
            <input
              name="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@example.com"
            />
          </label>
          <label>
            Password
            <input
              name="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Enter your password"
            />
          </label>
          {error && <p className="auth-error" role="alert">{error}</p>}
          <button className="auth-button primary full-width" type="submit" disabled={isSubmitting}>
            {isSubmitting ? <LoaderCircle className="spin" size={16} /> : <LogIn size={16} />}
            {isSubmitting ? 'Signing in...' : 'Log in'}
          </button>
          <Link className="auth-inline-link" to="/forgot-password">Forgot your password?</Link>
        </form>
      )}
    </AuthLayout>
  )
}
