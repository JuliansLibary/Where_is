// ---------------------------------------------------------------------------
// Core domain types matching backend schemas
// ---------------------------------------------------------------------------

export interface Category {
  id: number
  name: string
  icon?: string
  color?: string
}

export interface BoundingBox {
  x: number
  y: number
  width: number
  height: number
  /** Estimated real-world X position in meters */
  world_x?: number
  /** Estimated real-world Y position in meters */
  world_y?: number
}

export interface Observation {
  id: number
  object_id: number
  camera_id: number
  camera_name?: string
  timestamp: string
  confidence: number
  bounding_box: BoundingBox
  snapshot_path?: string
  is_visible: boolean
}

export interface WhereisObject {
  id: number
  name: string | null
  auto_label: string
  category_id?: number
  category?: Category
  created_at: string
  updated_at: string
  last_seen?: string
  is_currently_visible: boolean
  observation_count: number
  last_observation?: Observation
}

export interface ObjectDetail extends WhereisObject {
  observations: Observation[]
}

export interface Camera {
  id: number
  name: string
  url?: string
  is_active: boolean
  last_frame_at?: string
  resolution_w?: number
  resolution_h?: number
  fps?: number
  location_description?: string
}

export interface VoiceCommand {
  id: number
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
  version: string
  uptime_seconds: number
  object_count: number
  observation_count: number
  camera_count: number
  active_cameras: number
  db_size_mb: number
  last_detection_at?: string
  detections_today: number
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
