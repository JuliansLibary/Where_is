import axios from 'axios'
import type {
  WhereisObject,
  ObjectDetail,
  Observation,
  Camera,
  VoiceCommandResponse,
  SystemStatus,
  ObjectFilters,
} from '../types'

// ---------------------------------------------------------------------------
// Axios instances
// ---------------------------------------------------------------------------

/** Calls /api/v1/* → proxied to backend:8000 */
export const apiClient = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
  timeout: 10_000,
})

/** Calls /voice/* → proxied to voice:8001 (nginx keeps the /voice prefix) */
const voiceClient = axios.create({
  baseURL: '/',
  headers: { 'Content-Type': 'application/json' },
  timeout: 30_000, // Whisper can be slow
})

apiClient.interceptors.response.use(
  (res) => res,
  (err) => {
    console.error('[API Error]', err.response?.status, err.response?.data ?? err.message)
    return Promise.reject(err)
  },
)

voiceClient.interceptors.response.use(
  (res) => res,
  (err) => {
    console.error('[Voice Error]', err.response?.status, err.response?.data ?? err.message)
    return Promise.reject(err)
  },
)

// ---------------------------------------------------------------------------
// Objects
// ---------------------------------------------------------------------------

interface ObjectListResponse {
  items: WhereisObject[]
  total: number
  page: number
  page_size: number
}

export async function getObjects(filters?: ObjectFilters): Promise<WhereisObject[]> {
  const params: Record<string, unknown> = {}
  if (filters?.search) params.search = filters.search
  if (filters?.category_id != null) params.category_id = filters.category_id
  if (filters?.visible_only) params.visible_only = true
  if (filters?.page != null) params.page = filters.page
  if (filters?.page_size != null) params.page_size = filters.page_size

  const { data } = await apiClient.get<ObjectListResponse>('/objects', { params })
  return data.items ?? []
}

export async function getObject(id: string): Promise<ObjectDetail> {
  const { data } = await apiClient.get<ObjectDetail>(`/objects/${id}`)
  return data
}

/** Assign a user-readable name to an object */
export async function nameObject(id: string, name: string): Promise<WhereisObject> {
  const { data } = await apiClient.post<WhereisObject>(`/objects/${id}/name`, { user_name: name })
  return data
}

// ---------------------------------------------------------------------------
// Observations
// ---------------------------------------------------------------------------

interface RecentObservationsResponse {
  items: Observation[]
  total: number
  since_seconds: number
}

export async function getObservations(sinceSeconds = 60, limit = 100): Promise<Observation[]> {
  const { data } = await apiClient.get<RecentObservationsResponse>('/observations/recent', {
    params: { since_seconds: sinceSeconds, limit },
  })
  return data.items ?? []
}

// ---------------------------------------------------------------------------
// Voice  (routes to /voice/* → voice service via nginx proxy)
// ---------------------------------------------------------------------------

/** Send a text command to Jarvis and get a German response + optional TTS audio */
export async function sendVoiceCommand(text: string): Promise<VoiceCommandResponse> {
  const { data } = await voiceClient.post<VoiceCommandResponse>('/voice/command/text', { text })
  return data
}

/** Send recorded audio blob → Whisper → dialog → TTS response */
export async function sendVoiceAudio(audioBlob: Blob): Promise<VoiceCommandResponse> {
  const form = new FormData()
  form.append('file', audioBlob, 'audio.webm')
  const { data } = await voiceClient.post<VoiceCommandResponse>('/voice/command/audio', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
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
  const { data } = await apiClient.get<{ items: Camera[] } | Camera[]>('/cameras')
  return Array.isArray(data) ? data : (data as { items: Camera[] }).items ?? []
}
