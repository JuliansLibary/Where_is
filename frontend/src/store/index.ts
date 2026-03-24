import { create } from 'zustand'
import type { WhereisObject, Observation } from '../types'

interface AppState {
  // Data
  objects: WhereisObject[]
  selectedObject: WhereisObject | null
  recentObservations: Observation[]

  // Voice
  voiceActive: boolean
  lastVoiceResponse: string | null

  // WebSocket
  wsConnected: boolean

  // Actions
  setObjects: (objects: WhereisObject[]) => void
  upsertObject: (obj: WhereisObject) => void
  setSelectedObject: (obj: WhereisObject | null) => void
  setVoiceActive: (active: boolean) => void
  setLastVoiceResponse: (text: string | null) => void
  setWsConnected: (connected: boolean) => void
  addObservation: (obs: Observation) => void
  updateObjectVisibility: (objectId: number, visible: boolean) => void
}

export const useAppStore = create<AppState>((set) => ({
  objects: [],
  selectedObject: null,
  recentObservations: [],
  voiceActive: false,
  lastVoiceResponse: null,
  wsConnected: false,

  setObjects: (objects) => set({ objects }),

  upsertObject: (obj) =>
    set((state) => {
      const exists = state.objects.some((o) => o.id === obj.id)
      if (exists) {
        return { objects: state.objects.map((o) => (o.id === obj.id ? obj : o)) }
      }
      return { objects: [...state.objects, obj] }
    }),

  setSelectedObject: (obj) => set({ selectedObject: obj }),

  setVoiceActive: (active) => set({ voiceActive: active }),

  setLastVoiceResponse: (text) => set({ lastVoiceResponse: text }),

  setWsConnected: (connected) => set({ wsConnected: connected }),

  addObservation: (obs) =>
    set((state) => {
      const updated = [obs, ...state.recentObservations].slice(0, 50)
      return { recentObservations: updated }
    }),

  updateObjectVisibility: (objectId, visible) =>
    set((state) => ({
      objects: state.objects.map((o) =>
        o.id === objectId ? { ...o, is_currently_visible: visible } : o,
      ),
    })),
}))
