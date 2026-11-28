import api from './api'

export async function registerUser({ name, email, password }) {
  const response = await api.post('/auth/register', { name, email, password })
  return response.data
}

export async function verifyRegistrationOtp({ email, code }) {
  const response = await api.post('/auth/verify-otp', { email, code })
  return response.data
}

export async function resendRegistrationOtp({ email }) {
  const response = await api.post('/auth/resend-otp', { email })
  return response.data
}

export async function loginUser({ email, password }) {
  const response = await api.post('/auth/login', { email, password })
  return response.data
}

export async function logoutUser() {
  const response = await api.post('/auth/logout')
  return response.data
}

export async function fetchCurrentUser() {
  const response = await api.get('/auth/me')
  return response.data
}

export async function requestPasswordReset({ email }) {
  const response = await api.post('/auth/forgot-password', { email })
  return response.data
}

export async function resetPassword({ email, code, newPassword }) {
  const response = await api.post('/auth/reset-password', {
    email,
    code,
    new_password: newPassword,
  })
  return response.data
}
