export interface Host {
  api: {
    get(url: string, options: object): Promise<unknown>
    post(url: string, data: object, options: object): Promise<unknown>
  }
  pluginId?: string
}
export interface Status {
  enabled: boolean
  dry_run: boolean
  percent: number
  delay: number
  emby: string[]
  options: { title: string; value: string }[]
  active: number
  last_check: string
  queue: { targets?: string[]; key: string; server: string; title: string; percent: number; due: string }[]
  records: { time: string; title: string; server: string; status: string; reason: string }[]
}

export function client(host: Host) {
  return async function call<T>(path: string, body?: object, params?: object): Promise<T> {
    const url = 'plugin/' + (host.pluginId || 'AutoRemove') + '/' + path
    const options = { feedback: 'silent', timeout: 55000, params }
    const response: any = body ? await host.api.post(url, body, options) : await host.api.get(url, options)
    // MoviePilot 的插件客户端可能保留完整 envelope，也可能已经解包。
    if (response?.success === false) throw new Error(response.message || '请求失败')
    if (response?.success === true) return response.data
    return response
  }
}
export function errorMessage(e: any) {
  return e?.response?.data?.message || e?.message || '请求失败，请检查连接后重试'
}
