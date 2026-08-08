import { useEffect, useState } from 'react'

function App() {
  const [status, setStatus] = useState<'checking' | 'ok' | 'error'>('checking')

  useEffect(() => {
    fetch('http://localhost:8000/health')
      .then((res) => res.json())
      .then((data) => setStatus(data.status === 'ok' ? 'ok' : 'error'))
      .catch(() => setStatus('error'))
  }, [])

  return (
    <div style={{ fontFamily: 'sans-serif', padding: '2rem' }}>
      <h1>Scenario Generator</h1>
      <p>
        Backend status:{' '}
        {status === 'checking' && 'checking...'}
        {status === 'ok' && 'backend OK'}
        {status === 'error' && 'backend unreachable'}
      </p>
    </div>
  )
}

export default App
