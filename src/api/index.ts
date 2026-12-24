import axios from 'axios'
import type { Snapshot } from '../types'
const http = axios.create({ baseURL: '/', headers: { 'Content-Type': 'application/json' } })
http.interceptors.response.use(
  (response) => response,
  (error) =>
    Promise.reject(
      new Error(
        error.response?.data?.error ||
          (error.code === 'ERR_NETWORK' ? '无法连接后台，请检查本地服务。' : error.message) ||
          '请求失败',
      ),
    ),
)
export const snapshot = async (id = '', signal?: AbortSignal) =>
  (await http.get<Snapshot>('state?' + encodeURIComponent(id), { timeout: 5000, signal })).data
export const updateRoles = async (payload: object) =>
  (await http.post<{ selected: number[]; added: string[] }>('roles', payload)).data
export const savePreview = (id: string, image: string) => http.post('preview', { id, image })
export const updateCompany = (payload: object) => http.post('company', payload)
export const build = async (payload: object) => (await http.post<{ id: string }>('build', payload)).data
