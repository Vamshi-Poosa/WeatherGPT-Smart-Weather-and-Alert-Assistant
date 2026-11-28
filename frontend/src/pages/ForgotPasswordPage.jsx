import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { KeyRound, LoaderCircle, Mail } from 'lucide-react'
import AuthLayout from '../components/auth/AuthLayout'
import { requestPasswordReset, resetPassword } from '../services/authService'

export default function ForgotPasswordPage() {
  const navigate = useNavigate()
  const [step, setStep] = useState('request')
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleRequestReset(event) {
    event.preventDefault()
    setError('')
    setNotice('')
    setIsSubmitting(true)

    try {
      const result = await requestPasswordReset({ email: email.trim() })
      const sent = result.data?.email_sent
      const devCode = result.data?.dev_code
      setNotice(
        sent
          ? 'A 6-digit reset code was sent to your email. Enter it below.'
          : devCode
            ? `SMTP email is not configured locally. Development reset code: ${devCode}`
            : 'If an account exists for that email, a reset code has been generated. Enter your code below.',
      )
      setStep('verify')
    } catch (requestError) {
      setError(requestError?.message || 'Unable to process password reset request.')
    } finally {
      setIsSubmitting(false)
    }
  }

  async function handleConfirmReset(event) {
    event.preventDefault()
    setError('')
    setNotice('')
    setIsSubmitting(true)

    try {
      await resetPassword({ email: email.trim(), code: code.trim(), newPassword })
      navigate('/login', { replace: true })
    } catch (requestError) {
      setError(requestError?.message || 'Invalid or expired reset code.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Reset your password"
      description={
        step === 'request'
          ? 'Enter your account email to receive a 6-digit password reset code.'
          : 'Enter the verification code and choose a new password.'
      }
      footer={<>Remembered your password? <Link to="/login">Back to login</Link></>}
    >
      {step === 'request' ? (
        <form className="auth-form" onSubmit={handleRequestReset}>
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
          {error && <p className="auth-error" role="alert">{error}</p>}
          <button className="auth-button primary full-width" type="submit" disabled={isSubmitting}>
            {isSubmitting ? <LoaderCircle className="spin" size={16} /> : <Mail size={16} />}
            {isSubmitting ? 'Sending code...' : 'Request reset code'}
          </button>
        </form>
      ) : (
        <form className="auth-form" onSubmit={handleConfirmReset}>
          <label>
            Reset code
            <input
              name="code"
              required
              value={code}
              onChange={(event) => setCode(event.target.value)}
              placeholder="6-digit code"
            />
          </label>
          <label>
            New password
            <input
              name="newPassword"
              type="password"
              autoComplete="new-password"
              minLength={8}
              required
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              placeholder="At least 8 characters"
            />
          </label>
          {notice && <p className="auth-success" role="status">{notice}</p>}
          {error && <p className="auth-error" role="alert">{error}</p>}
          <button className="auth-button primary full-width" type="submit" disabled={isSubmitting}>
            {isSubmitting ? <LoaderCircle className="spin" size={16} /> : <KeyRound size={16} />}
            {isSubmitting ? 'Updating password...' : 'Reset password'}
          </button>
        </form>
      )}
    </AuthLayout>
  )
}
