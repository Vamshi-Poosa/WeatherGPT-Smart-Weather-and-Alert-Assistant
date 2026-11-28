import api from './api'

export async function fetchSettings() {
  const response = await api.get('/settings')
  return response.data
}

export async function updateProfileSettings({ name, email }) {
  const response = await api.patch('/settings/profile', { name, email })
  return response.data
}

export async function changePasswordSettings({ currentPassword, newPassword }) {
  const response = await api.post('/settings/password', {
    current_password: currentPassword,
    new_password: newPassword,
  })
  return response.data
}

export async function updateAppearanceSettings(theme) {
  const response = await api.patch('/settings/appearance', { theme })
  return response.data
}

export async function updateMemorySettings({ customMemory, permissions }) {
  const response = await api.put('/settings/memory', {
    custom_memory: customMemory,
    permissions,
  })
  return response.data
}

export async function resetPermissionsSettings() {
  const response = await api.post('/settings/reset-permissions')
  return response.data
}

export async function deleteAllChatsSettings() {
  const response = await api.delete('/settings/chats')
  return response.data
}

export async function deleteAccountSettings({ password }) {
  const response = await api.delete('/settings/account', {
    data: { password },
  })
  return response.data
}
