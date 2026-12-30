// 数据溯源 / 管理员数据管理接口。
// 公共溯源和遗产详情不需要 token；/admin/* 需要管理员 token。

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8001'

async function request(path, { method = 'GET', params, body, token } = {}) {
  const url = new URL(API_BASE + path)
  Object.entries(params || {}).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      url.searchParams.set(key, String(value))
    }
  })

  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`

  let response
  try {
    response = await fetch(url.toString(), {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body)
    })
  } catch {
    throw new Error('无法连接后端，请确认 8001 端口服务已启动')
  }

  let json
  try {
    json = await response.json()
  } catch {
    throw new Error(`接口 ${path} 返回格式异常（HTTP ${response.status}）`)
  }

  if (!response.ok) {
    const error = new Error(json.detail || json.msg || `请求失败（HTTP ${response.status}）`)
    error.status = response.status
    error.code = json.code
    throw error
  }
  if (json.code !== 200) {
    const error = new Error(json.msg || `查询失败（code ${json.code}）`)
    error.code = json.code
    throw error
  }
  return json.data
}

export function getTrace(traceId) {
  return request(`/trace/${encodeURIComponent(traceId)}`)
}

export function searchHeritages(keyword, limit = 20) {
  return request('/heritage/search', { params: { keyword, limit } })
}

export function getHeritageDetail(id) {
  return request(`/heritage/detail/${encodeURIComponent(id)}`)
}

export function getHeritagesByIds(ids) {
  return request('/heritage/batch', { params: { ids: ids.join(',') } })
}

export function adminLogin(password) {
  return request('/admin/login', { method: 'POST', body: { password } })
}

export function getAdminMeta(token) {
  return request('/admin/meta', { token })
}

export function getAdminHeritages(params, token) {
  return request('/admin/heritages', { params, token })
}

export function createHeritage(payload, token) {
  return request('/admin/heritages', { method: 'POST', body: payload, token })
}

export function updateHeritage(id, payload, token) {
  return request(`/admin/heritages/${encodeURIComponent(id)}`, {
    method: 'PUT',
    body: payload,
    token
  })
}

export function deleteHeritage(id, token) {
  return request(`/admin/heritages/${encodeURIComponent(id)}`, {
    method: 'DELETE',
    token
  })
}

export function restoreHeritage(id, token) {
  return request(`/admin/trash/${encodeURIComponent(id)}/restore`, {
    method: 'POST',
    token
  })
}

export function purgeHeritage(id, token) {
  return request(`/admin/trash/${encodeURIComponent(id)}`, {
    method: 'DELETE',
    token
  })
}

export function getTrash(token) {
  return request('/admin/trash', { token })
}

export function emptyTrash(token) {
  return request('/admin/trash', { method: 'DELETE', token })
}

export function importHeritages(items, token, dryRun = false) {
  return request('/admin/heritages/import', {
    method: 'POST',
    body: { items, dry_run: dryRun },
    token
  })
}

export function exportHeritages(params, token) {
  return request('/admin/heritages/export', {
    params: { ...params, limit: 3000, test_only: true },
    token
  })
}

export function extractHeritageFields(name, text, token) {
  return request('/admin/heritages/extract', {
    method: 'POST',
    body: { name, text },
    token
  })
}
