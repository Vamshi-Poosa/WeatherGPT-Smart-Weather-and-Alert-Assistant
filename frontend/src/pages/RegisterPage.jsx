import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { LoaderCircle, RefreshCw, ShieldCheck, UserPlus } from 'lucide-react'
import AuthLayout from '../components/auth/AuthLayout'
import { useAuth } from '../context/AuthContext'

export default function RegisterPage() {
  const { register, verifyOtp, resendOtp } = useAuth()
  const navigate = useNavigate()
  const [step, setStep] = useState('details')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [otpCode, setOtpCode] = useState('')
  const [statusMessage, setStatusMessage] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function submitDetails(event) {
    event.preventDefault()
    setError('')
    setStatusMessage('')

    if (name.trim().length < 2) {
      setError('Name must be at least 2 characters.')
      return
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }

    setIsSubmitting(true)
    try {
      const data = await register({ name: name.trim(), email: email.trim(), password })
      if (data?.email_sent) {
        setStatusMessage(`We sent a 6-digit verification OTP to ${email.trim()}.`)
      } else if (data?.dev_otp) {
        setStatusMessage(
          `SMTP email is not configured locally. Development OTP: ${data.dev_otp}`,
        )
      } else {
        setStatusMessage('Enter the 6-digit verification OTP sent to your email.')
      }
      setStep('otp')
    } catch (requestError) {
      setError(requestError?.message || 'Unable to create account.')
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
      navigate('/app', { replace: true })
    } catch (requestError) {
      setError(requestError?.message || 'Invalid or expired OTP code.')
    } finally {
      setIsSubmitting(false)
    }
  }

  async function handleResend() {
    setError('')
    setIsSubmitting(true)
    try {
      const data = await resendOtp({ email: email.trim() })
      if (data?.email_sent) {
        setStatusMessage(`A new 6-digit OTP was sent to ${email.trim()}.`)
      } else if (data?.dev_otp) {
        setStatusMessage(`New development OTP: ${data.dev_otp}`)
      }
    } catch (requestError) {
      setError(requestError?.message || 'Unable to resend OTP.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title={step === 'details' ? 'Create your account' : 'Verify your email'}
      description={
        step === 'details'
          ? 'Sign up to save places, manage alerts, and access your WeatherGPT workspace.'
          : `Enter the 6-digit OTP issued for ${email.trim()} to activate your account.`
      }
      footer={<>Already registered? <Link to="/login">Log in</Link></>}
    >
      {step === 'details' ? (
        <form className="auth-form" onSubmit={submitDetails}>
          <label>
            Name
            <input
              name="name"
              autoComplete="name"
              required
              minLength={2}
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Your name"
            />
          </label>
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
              autoComplete="new-password"
              minLength={8}
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="At least 8 characters"
            />
          </label>
          <label>
            Confirm password
            <input
              name="confirmPassword"
              type="password"
              autoComplete="new-password"
              minLength={8}
              required
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              placeholder="Re-enter your password"
            />
          </label>
          {error && <p className="auth-error" role="alert">{error}</p>}
          <button className="auth-button primary full-width" type="submit" disabled={isSubmitting}>
            {isSubmitting ? <LoaderCircle className="spin" size={16} /> : <UserPlus size={16} />}
            {isSubmitting ? 'Sending verification OTP...' : 'Continue with email OTP'}
          </button>
        </form>
      ) : (
        <form className="auth-form" onSubmit={submitOtp}>
          {statusMessage && <p className="auth-success" role="status">{statusMessage}</p>}
          <label>
            6-digit OTP code
            <input
              name="otpCode"
              inputMode="numeric"
              autoComplete="one-time-code"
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
            {isSubmitting ? 'Verifying OTP...' : 'Verify OTP & Open Workspace'}
          </button>
          <button
            type="button"
            className="auth-button secondary full-width"
            onClick={handleResend}
            disabled={isSubmitting}
          >
            <RefreshCw size={15} />
            Resend OTP
          </button>
        </form>
      )}
    </AuthLayout>
  )
}
