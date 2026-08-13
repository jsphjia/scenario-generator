import { useEffect, useState } from 'react'
import { useViewerScene } from './features/viewer/useViewerScene'
import { SceneCanvas } from './features/viewer/SceneCanvas'
import { PlaybackController } from './features/viewer/PlaybackController'

const API_BASE = 'http://localhost:8000'

function App() {
  const [status, setStatus] = useState<'checking' | 'ok' | 'error'>('checking')

  useEffect(() => {
    fetch(`${API_BASE}/health`)
      .then((res) => res.json())
      .then((data) => setStatus(data.status === 'ok' ? 'ok' : 'error'))
      .catch(() => setStatus('error'))
  }, [])

  const [prompt, setPrompt] = useState('')
  const [generating, setGenerating] = useState(false)
  const [generateError, setGenerateError] = useState<string | null>(null)
  const [scenarioId, setScenarioId] = useState<string | null>(null)
  const [currentTime, setCurrentTime] = useState(0)

  const { scene, loading: sceneLoading, error: sceneError } = useViewerScene(scenarioId)

  const handleGenerate = async () => {
    if (!prompt.trim() || generating) {
      return
    }
    setGenerating(true)
    setGenerateError(null)
    setScenarioId(null)
    try {
      const res = await fetch(`${API_BASE}/scenarios`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt }),
      })
      if (!res.ok) {
        const detail = await res.text()
        throw new Error(`generation failed (${res.status}): ${detail}`)
      }
      const data = (await res.json()) as { id: string }
      setScenarioId(data.id)
    } catch (err) {
      setGenerateError(err instanceof Error ? err.message : String(err))
    } finally {
      setGenerating(false)
    }
  }

  const lastFrameT = scene && scene.frames.length > 0 ? scene.frames[scene.frames.length - 1].t : 0

  return (
    <div style={{ fontFamily: 'sans-serif', padding: '2rem' }}>
      <h1>Scenario Generator</h1>
      <p>
        Backend status:{' '}
        {status === 'checking' && 'checking...'}
        {status === 'ok' && 'backend OK'}
        {status === 'error' && 'backend unreachable'}
      </p>

      <div style={{ marginTop: '1.5rem', maxWidth: '640px' }}>
        <label htmlFor="prompt-input" style={{ display: 'block', marginBottom: '0.5rem' }}>
          Describe a scenario:
        </label>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <input
            id="prompt-input"
            type="text"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="e.g. A truck cuts off the ego car on a 3 lane highway."
            style={{ flex: 1, padding: '0.5rem' }}
            disabled={generating}
          />
          <button onClick={handleGenerate} disabled={generating || !prompt.trim()}>
            {generating ? 'Generating...' : 'Generate'}
          </button>
        </div>
        {generating && (
          <p style={{ color: '#666' }}>
            Running local LLM extraction -- this can take 10-30s...
          </p>
        )}
        {generateError && <p style={{ color: 'crimson' }}>{generateError}</p>}
      </div>

      {scenarioId && (
        <div style={{ marginTop: '2rem' }}>
          <h2>Scenario: {scenarioId}</h2>
          {sceneLoading && <p>Loading viewer scene...</p>}
          {sceneError && <p style={{ color: 'crimson' }}>{sceneError}</p>}
          {scene && (
            <>
              <SceneCanvas scene={scene} currentTime={currentTime} />
              <PlaybackController duration={lastFrameT} onTimeChange={setCurrentTime} />
            </>
          )}
        </div>
      )}
    </div>
  )
}

export default App
