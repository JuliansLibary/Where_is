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

  const { data } = await apiClient.get<WhereisObject[]>('/objects', { params })
  return data
}

export async function getObject(id: number): Promise<ObjectDetail> {
  const { data } = await apiClient.get<ObjectDetail>(`/objects/${id}`)
  return data
}

export async function nameObject(id: number, name: string): Promise<WhereisObject> {
  const { data } = await apiClient.patch<WhereisObject>(`/objects/${id}`, { name })
  return data
}

// ---------------------------------------------------------------------------
// Observations
// ---------------------------------------------------------------------------

export async function getObservations(objectId?: number, limit = 50): Promise<Observation[]> {
  const params: Record<string, unknown> = { limit }
  if (objectId != null) params.object_id = objectId
  const { data } = await apiClient.get<Observation[]>('/observations', { params })
  return data
}

// ---------------------------------------------------------------------------
// Voice
// ---------------------------------------------------------------------------

export async function sendVoiceCommand(text: string): Promise<VoiceCommandResponse> {
  const { data } = await axios.post<VoiceCommandResponse>('/voice/command/text', { text })
  return data
}

export async function sendVoiceAudio(audioBlob: Blob): Promise<VoiceCommandResponse> {
  const form = new FormData()
  form.append('file', audioBlob, 'audio.webm')
  const { data } = await axios.post<VoiceCommandResponse>('/voice/command/audio', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

// ---------------------------------------------------------------------------
// System / cameras
// ---------------------------------------------------------------------------

export async function getSystemStatus(): Promise<SystemStatus> {
  const { data } = await apiClient.get<SystemStatus>('/status')
  return data
}

export async function getCameras(): Promise<Camera[]> {
  const { data } = await apiClient.get<Camera[]>('/cameras')
  return data
}
