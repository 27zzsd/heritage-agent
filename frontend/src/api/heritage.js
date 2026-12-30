// 世界遗产统计接口统一封装。
// 图表只从这里取数，不写死统计值，也不让模型生成图表数据。

import { authHeaders } from '../utils/auth'

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8001'

async function request(path, params = {}) {
  const url = new URL(API_BASE + path)
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      url.searchParams.set(key, String(value))
    }
  })

  let response
  try {
    // /heritage 当前公开；带 token 是为了整合后若统一鉴权可直接生效
    response = await fetch(url.toString(), { headers: authHeaders() })
  } catch (error) {
    throw new Error('无法连接后端，请确认 8001 端口服务已启动')
  }

  let json
  try {
    json = await response.json()
  } catch (error) {
    throw new Error(`接口 ${path} 返回格式异常（HTTP ${response.status}）`)
  }

  if (!response.ok) {
    throw new Error(json.msg || `请求失败（HTTP ${response.status}）`)
  }
  if (json.code !== 200) {
    throw new Error(json.msg || `查询失败（code ${json.code}）`)
  }
  return json.data
}

export function fetchHeritageTimeline(params = {}) {
  return request('/heritage/timeline', params)
}

export function fetchHeritageCategories(params = {}) {
  return request('/heritage/categories', params)
}

export function fetchHeritageCountries() {
  return request('/heritage/countries')
}

export function fetchHeritageMap(params = {}) {
  return request('/heritage/map', params)
}
