// ---------------------------------------------------------------------------
// Core domain types matching backend schemas
// ---------------------------------------------------------------------------

export interface Category {
  id: number
  name: string
  icon?: string
  color?: string
}

export interface ObservationBrief {
  id: string
  timestamp: string
  position_x?: number | null
  position_y?: number | null
  bbox_x?: number | null
  bbox_y?: number | null
  bbox_w?: number | null
  bbox_h?: number | null
  confidence?: number | null
  camera_id?: string | null
  snapshot_path?: string | null
}

export interface Observation {
  id: string
  object_id: string
  timestamp: string
  position_x?: number | null
  position_y?: number | null
  bbox_x?: number | null
  bbox_y?: number | null
  bbox_w?: number | null
  bbox_h?: number | null
  confidence?: number | null
  camera_id?: string | null
  snapshot_path?: string | null
}

export interface WhereisObject {
  id: string
  /** User-given name */
  user_name: string | null
  /** Detected class label from the vision model */
  auto_label: string | null
  category_id?: number | null
  category?: Category | null
  is_active: boolean
  track_id?: string | null
  created_at: string
  updated_at: string
  // Fields from ObjectDetail (present when fetching a single object)
  last_observation?: ObservationBrief | null
  embedding_count?: number
  observation_count?: number
  is_currently_visible?: boolean
}

export interface ObjectDetail extends WhereisObject {
  observations?: Observation[]
}

export interface Camera {
  id: string
  name: string
  rtsp_url?: string | null
  room_name?: string | null
  calibration_params?: Record<string, unknown> | null
  is_active: boolean
  created_at: string
}

export interface VoiceCommand {
  id: string
  text: string
  intent: string
  response_text: string
  timestamp: string
  success: boolean
}

export interface VoiceCommandResponse {
  response_text: string
  intent: string
  data: Record<string, unknown>
  success: boolean
  audio_base64?: string
}

export interface SystemStatus {
  status: string
  timestamp: string
  version: string
  database: {
    healthy: boolean
    total_objects: number
    active_objects: number
  }
  cameras: Array<{ id: string; name: string; room: string | null; is_active: boolean }>
  recent_activity: { has_activity_last_5min: boolean }
}

export interface AppSettings {
  no_snapshots: boolean
  delete_after_days: string
  voice_language: string
  voice_sensitivity: string
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

// Filter / query helpers
export interface ObjectFilters {
  search?: string
  category_id?: number
  visible_only?: boolean
  page?: number
  page_size?: number
}
