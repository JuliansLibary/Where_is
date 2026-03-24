import { Outlet } from 'react-router-dom'
import Layout from './components/Layout'
import VoiceOverlay from './components/VoiceOverlay'
import { useWebSocket } from './hooks/useWebSocket'

export default function App() {
  // Initialise WebSocket connection at app root
  useWebSocket()

  return (
    <Layout>
      <Outlet />
      <VoiceOverlay />
    </Layout>
  )
}
