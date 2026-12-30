// 前端登录态统一管理：token、用户名、退出、过期判断、Authorization 头。
// 注意：localStorage 只用于本机课程项目演示；真正的接口鉴权在后端。

const TOKEN_KEY = 'access_token'
const TOKEN_TYPE_KEY = 'token_type'
const USERNAME_KEY = 'username'
const USER_ID_KEY = 'user_id'
const EMAIL_KEY = 'email'

export function saveAuth(data) {
  localStorage.setItem(TOKEN_KEY, data.access_token)
  localStorage.setItem(TOKEN_TYPE_KEY, data.token_type || 'bearer')
  localStorage.setItem(USERNAME_KEY, data.username || '')
  if (data.user_id !== undefined && data.user_id !== null) {
    localStorage.setItem(USER_ID_KEY, String(data.user_id))
  }
  if (data.email) localStorage.setItem(EMAIL_KEY, data.email)
}

export function clearAuth() {
  ;[TOKEN_KEY, TOKEN_TYPE_KEY, USERNAME_KEY, USER_ID_KEY, EMAIL_KEY].forEach((key) => {
    localStorage.removeItem(key)
  })
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function getUsername() {
  return localStorage.getItem(USERNAME_KEY) || ''
}

export function authHeaders() {
  const token = getToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

export function decodeJwtPayload(token) {
  if (!token || typeof token !== 'string') return null
  try {
    const part = token.split('.')[1]
    if (!part) return null
    const base64 = part.replace(/-/g, '+').replace(/_/g, '/')
    const padded = base64 + '='.repeat((4 - (base64.length % 4)) % 4)
    const bytes = Uint8Array.from(atob(padded), (char) => char.charCodeAt(0))
    return JSON.parse(new TextDecoder().decode(bytes))
  } catch {
    return null
  }
}

export function isTokenExpired(token = getToken()) {
  const payload = decodeJwtPayload(token)
  if (!payload || !payload.exp) return true
  // 提前 10 秒视为过期，避免刚好卡在边缘
  return payload.exp * 1000 <= Date.now() + 10_000
}

export function hasValidSession() {
  return Boolean(getToken() && getUsername() && !isTokenExpired())
}
