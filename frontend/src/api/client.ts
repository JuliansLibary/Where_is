import axios from 'axios'
import type {
  WhereisObject,
  ObjectDetail,
  Observation,
  Camera,
  VoiceCommandResponse,
  SystemStatus,
  ObjectFilters,
  AppSettings,
} from '../types'

// ---------------------------------------------------------------------------
// Axios instance
// ---------------------------------------------------------------------------

export const apiClient = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
  timeout: 10_000,
})

apiClient.interceptors.response.use(
  (res) => res,
  (err) => {
    console.error('[API Error]', err.response?.status, err.response?.data ?? err.message)
    return Promise.reject(err)
  },
)

// ---------------------------------------------------------------------------
// Objects
// ---------------------------------------------------------------------------

export async function getObjects(filters?: ObjectFilters): Promise<WhereisObject[]> {
  const params: Record<string, unknown> = {}
  if (filters?.search) params.search = filters.search
  if (filters?.category_id != null) params.category_id = filters.category_id
  if (filters?.visible_only) params.visible_only = true
  if (filters?.page != null) params.page = filters.page
  if (filters?.page_size != null) params.page_size = filters.page_size

  const { data } = await apiClient.get<{ items: WhereisObject[]; total: number }>('/objects', { params })
  return data.items
}

export async function getObject(id: string): Promise<ObjectDetail> {
  const { data } = await apiClient.get<ObjectDetail>(`/objects/${id}`)
  return data
}

export async function nameObject(id: string, name: string): Promise<WhereisObject> {
  const { data } = await apiClient.post<WhereisObject>(`/objects/${id}/name`, { user_name: name })
  return data
}

// ---------------------------------------------------------------------------
// Observations
// ---------------------------------------------------------------------------

export interface ObservationWithObject extends Observation {
  object_user_name?: string | null
  object_auto_label?: string | null
  object_is_active?: boolean
}

export async function getRecentObservations(sinceSeconds = 300, limit = 50): Promise<ObservationWithObject[]> {
  const { data } = await apiClient.get<{ items: ObservationWithObject[]; total: number; since_seconds: number }>(
    '/observations/recent',
    { params: { since_seconds: sinceSeconds, limit } },
  )
  return data.items
}

export async function getObjectObservations(objectId: string, page = 1, pageSize = 50): Promise<Observation[]> {
  const { data } = await apiClient.get<{ items: Observation[]; total: number }>(
    `/objects/${objectId}/observations`,
    { params: { page, page_size: pageSize } },
  )
  return data.items
}

// ---------------------------------------------------------------------------
// Voice
// ---------------------------------------------------------------------------

export async function sendVoiceCommand(text: string): Promise<VoiceCommandResponse> {
  const { data } = await apiClient.post<VoiceCommandResponse>('/voice/command', { text })
  return data
}

export async function sendVoiceAudio(audioBlob: Blob): Promise<VoiceCommandResponse> {
  const arrayBuffer = await audioBlob.arrayBuffer()
  const bytes = new Uint8Array(arrayBuffer)
  let binary = ''
  for (let i = 0; i < bytes.byteLength; i++) binary += String.fromCharCode(bytes[i])
  const audio_base64 = btoa(binary)
  const { data } = await apiClient.post<VoiceCommandResponse>('/voice/command', {
    text: '(Sprachnachricht)',
    audio_base64,
  })
  return data
}

// ---------------------------------------------------------------------------
// System / cameras
// ---------------------------------------------------------------------------

export async function getSystemStatus(): Promise<SystemStatus> {
  const { data } = await apiClient.get<SystemStatus>('/system/status')
  return data
}

export async function getCameras(): Promise<Camera[]> {
  const { data } = await apiClient.get<{ items: Camera[]; total: number }>('/cameras')
  return data.items
}

export async function getCalibration(cameraId: string): Promise<Record<string, unknown>> {
  const { data } = await apiClient.get<Record<string, unknown>>(`/cameras/${cameraId}/calibration`)
  return data
}

export async function updateCalibration(
  cameraId: string,
  calibrationParams: Record<string, unknown>,
): Promise<Record<string, unknown>> {
  const { data } = await apiClient.put<Record<string, unknown>>(
    `/cameras/${cameraId}/calibration`,
    { calibration_params: calibrationParams },
  )
  return data
}

// ---------------------------------------------------------------------------
// Settings
// ---------------------------------------------------------------------------

export async function getSettings(): Promise<AppSettings> {
  const { data } = await apiClient.get<AppSettings>('/system/settings')
  return data
}

export async function saveSettings(settings: AppSettings): Promise<AppSettings> {
  const { data } = await apiClient.put<AppSettings>('/system/settings', settings)
  return data
}
