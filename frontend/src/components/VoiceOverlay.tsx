import { useState, useRef, useEffect, useCallback } from 'react'
import { Mic, MicOff, X, Volume2 } from 'lucide-react'
import { useAppStore } from '../store'
import { sendVoiceAudio, sendVoiceCommand } from '../api/client'

type RecordingState = 'idle' | 'recording' | 'processing'

export default function VoiceOverlay() {
  const voiceActive = useAppStore((s) => s.voiceActive)
  const setVoiceActive = useAppStore((s) => s.setVoiceActive)
  const lastVoiceResponse = useAppStore((s) => s.lastVoiceResponse)
  const setLastVoiceResponse = useAppStore((s) => s.setLastVoiceResponse)

  const [recordingState, setRecordingState] = useState<RecordingState>('idle')
  const [transcript, setTranscript] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [textInput, setTextInput] = useState('')

  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const audioRef = useRef<HTMLAudioElement | null>(null)

  const stopRecording = useCallback(async () => {
    const mr = mediaRecorderRef.current
    if (!mr || mr.state === 'inactive') return

    setRecordingState('processing')
    mr.stop()
  }, [])

  const startRecording = useCallback(async () => {
    setError(null)
    setTranscript('')
    setLastVoiceResponse(null)
    chunksRef.current = []

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mr = new MediaRecorder(stream, { mimeType: 'audio/webm;codecs=opus' })
      mediaRecorderRef.current = mr

      mr.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data)
      }

      mr.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop())
        const blob = new Blob(chunksRef.current, { type: 'audio/webm' })
        try {
          const resp = await sendVoiceAudio(blob)
          setLastVoiceResponse(resp.response_text)
          setTranscript(resp.response_text)
          if (resp.audio_base64) {
            playAudio(resp.audio_base64)
          }
        } catch (err) {
          console.error(err)
          setError('Fehler bei der Sprachverarbeitung.')
        } finally {
          setRecordingState('idle')
        }
      }

      mr.start()
      setRecordingState('recording')
    } catch (err) {
      console.error(err)
      setError('Mikrofon konnte nicht geöffnet werden.')
      setRecordingState('idle')
    }
  }, [setLastVoiceResponse])

  const toggleRecording = useCallback(() => {
    if (recordingState === 'recording') {
      stopRecording()
    } else if (recordingState === 'idle') {
      startRecording()
    }
  }, [recordingState, startRecording, stopRecording])

  const sendText = useCallback(async () => {
    if (!textInput.trim()) return
    const text = textInput.trim()
    setTextInput('')
    setError(null)
    setRecordingState('processing')
    try {
      const resp = await sendVoiceCommand(text)
      setLastVoiceResponse(resp.response_text)
      setTranscript(resp.response_text)
      if (resp.audio_base64) playAudio(resp.audio_base64)
    } catch (err) {
      console.error(err)
      setError('Fehler beim Senden des Befehls.')
    } finally {
      setRecordingState('idle')
    }
  }, [textInput, setLastVoiceResponse])

  function playAudio(base64: string) {
    try {
      const binary = atob(base64)
      const bytes = new Uint8Array(binary.length)
      for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i)
      const blob = new Blob([bytes], { type: 'audio/wav' })
      const url = URL.createObjectURL(blob)
      if (audioRef.current) {
        audioRef.current.pause()
      }
      const audio = new Audio(url)
      audioRef.current = audio
      audio.play().catch(console.warn)
      audio.onended = () => URL.revokeObjectURL(url)
    } catch (err) {
      console.warn('Audio playback error:', err)
    }
  }

  // Close on Escape
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (recordingState === 'recording') stopRecording()
        else setVoiceActive(false)
      }
      if (e.key === 'Enter' && voiceActive && textInput) {
        sendText()
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [recordingState, stopRecording, setVoiceActive, voiceActive, textInput, sendText])

  if (!voiceActive) {
    return (
      <button
        className="voice-fab"
        onClick={() => setVoiceActive(true)}
        title="Spracheingabe öffnen"
      >
        <Mic size={22} />
        <style>{`
          .voice-fab {
            position: fixed;
            bottom: 2rem;
            right: 2rem;
            width: 52px;
            height: 52px;
            border-radius: 50%;
            background: var(--accent);
            color: #000;
            border: none;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            box-shadow: 0 4px 20px rgba(0,212,255,0.4);
            transition: all var(--transition);
            z-index: 50;
          }
          .voice-fab:hover {
            transform: scale(1.08);
            box-shadow: 0 6px 28px rgba(0,212,255,0.6);
          }
        `}</style>
      </button>
    )
  }

  return (
    <div className="voice-panel">
      {/* Header */}
      <div className="voice-panel__header">
        <div className="voice-panel__title">
          <Volume2 size={16} color="var(--accent)" />
          <span>JARVIS Spracheingabe</span>
        </div>
        <button
          className="voice-panel__close"
          onClick={() => {
            if (recordingState === 'recording') stopRecording()
            setVoiceActive(false)
          }}
        >
          <X size={16} />
        </button>
      </div>

      {/* Mic button */}
      <div className="voice-panel__mic-area">
        <button
          className={`voice-mic-btn${recordingState === 'recording' ? ' voice-mic-btn--active' : ''}${recordingState === 'processing' ? ' voice-mic-btn--processing' : ''}`}
          onClick={toggleRecording}
          disabled={recordingState === 'processing'}
        >
          {recordingState === 'recording' ? (
            <MicOff size={28} />
          ) : recordingState === 'processing' ? (
            <div className="spinner" />
          ) : (
            <Mic size={28} />
          )}

          {/* Pulse rings */}
          {recordingState === 'recording' && (
            <>
              <span className="voice-ring voice-ring--1" />
              <span className="voice-ring voice-ring--2" />
            </>
          )}
        </button>

        <div className="voice-panel__hint">
          {recordingState === 'idle' && 'Klicken zum Sprechen'}
          {recordingState === 'recording' && 'Aufnahme läuft… (klicken zum Stoppen)'}
          {recordingState === 'processing' && 'Verarbeite…'}
        </div>
      </div>

      {/* Response / transcript */}
      {(transcript || lastVoiceResponse) && (
        <div className="voice-panel__response">
          <div className="voice-panel__response-label">Antwort</div>
          <div className="voice-panel__response-text">
            {transcript || lastVoiceResponse}
          </div>
        </div>
      )}

      {error && (
        <div className="voice-panel__error">{error}</div>
      )}

      {/* Text fallback */}
      <div className="voice-panel__text-input">
        <input
          className="input"
          placeholder="Oder Text eingeben…"
          value={textInput}
          onChange={(e) => setTextInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && sendText()}
          disabled={recordingState !== 'idle'}
        />
        <button
          className="btn btn--primary"
          onClick={sendText}
          disabled={!textInput.trim() || recordingState !== 'idle'}
        >
          Senden
        </button>
      </div>

      <style>{`
        .voice-panel {
          position: fixed;
          bottom: 2rem;
          right: 2rem;
          width: 320px;
          background: var(--surface);
          border: 1px solid var(--border-hover);
          border-radius: var(--radius-lg);
          padding: 1.25rem;
          z-index: 60;
          box-shadow: var(--shadow), var(--shadow-accent);
          animation: scale-in 0.2s ease forwards;
          display: flex;
          flex-direction: column;
          gap: 1rem;
        }

        .voice-panel__header {
          display: flex;
          align-items: center;
          justify-content: space-between;
        }

        .voice-panel__title {
          display: flex;
          align-items: center;
          gap: 6px;
          font-size: 0.78rem;
          font-weight: 600;
          text-transform: uppercase;
          letter-spacing: 0.1em;
          color: var(--accent);
        }

        .voice-panel__close {
          background: none;
          border: none;
          cursor: pointer;
          color: var(--text-dim);
          padding: 4px;
          border-radius: var(--radius-sm);
          display: flex;
          align-items: center;
          transition: color var(--transition);
        }
        .voice-panel__close:hover { color: var(--text); }

        .voice-panel__mic-area {
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 0.75rem;
        }

        .voice-mic-btn {
          position: relative;
          width: 70px;
          height: 70px;
          border-radius: 50%;
          background: var(--accent-dim);
          border: 2px solid var(--accent);
          color: var(--accent);
          cursor: pointer;
          display: flex;
          align-items: center;
          justify-content: center;
          transition: all var(--transition);
        }

        .voice-mic-btn:hover:not(:disabled) {
          background: var(--accent);
          color: #000;
          box-shadow: 0 0 24px var(--accent-glow);
        }

        .voice-mic-btn--active {
          background: rgba(255, 68, 102, 0.15) !important;
          border-color: var(--danger) !important;
          color: var(--danger) !important;
        }

        .voice-mic-btn--processing {
          opacity: 0.6;
          cursor: default;
        }

        .voice-ring {
          position: absolute;
          inset: 0;
          border-radius: 50%;
          border: 2px solid var(--danger);
          animation: ripple 1.4s ease-out infinite;
        }
        .voice-ring--2 {
          animation-delay: 0.7s;
        }

        .voice-panel__hint {
          font-size: 0.78rem;
          color: var(--text-dim);
          text-align: center;
        }

        .voice-panel__response {
          background: var(--surface-3);
          border: 1px solid var(--border);
          border-radius: var(--radius-sm);
          padding: 0.75rem;
        }

        .voice-panel__response-label {
          font-size: 0.68rem;
          text-transform: uppercase;
          letter-spacing: 0.08em;
          color: var(--accent);
          margin-bottom: 0.4rem;
        }

        .voice-panel__response-text {
          font-size: 0.88rem;
          color: var(--text);
          line-height: 1.5;
        }

        .voice-panel__error {
          font-size: 0.8rem;
          color: var(--danger);
          background: var(--danger-dim);
          padding: 0.5rem 0.75rem;
          border-radius: var(--radius-sm);
        }

        .voice-panel__text-input {
          display: flex;
          gap: 0.5rem;
        }

        .voice-panel__text-input .input {
          flex: 1;
        }
      `}</style>
    </div>
  )
}
