import React, { useState, useEffect } from 'react'
import { 
  Play, 
  Globe, 
  MapPin, 
  CheckCircle2, 
  AlertCircle, 
  Loader2, 
  FileSpreadsheet, 
  ArrowRight,
  ShieldCheck,
  Search,
  Cpu
} from 'lucide-react'

export default function RunPipeline({ countriesData, onRunComplete, onNavigate }) {
  const { countries = {}, cities = {} } = countriesData || {}

  const [selectedCountry, setSelectedCountry] = useState('US')
  const [selectedCity, setSelectedCity] = useState('New York')
  const [leadCount, setLeadCount] = useState(20)
  const [minScore, setMinScore] = useState(60)

  const [activeRunId, setActiveRunId] = useState(null)
  const [runState, setRunState] = useState(null) // { status, progress, leads_found, csv_path, errors }
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState(null)

  // Update default city when country changes
  const handleCountryChange = (e) => {
    const code = e.target.value
    setSelectedCountry(code)
    const availableCities = cities[code] || []
    if (availableCities.length > 0) {
      setSelectedCity(availableCities[0])
    } else {
      setSelectedCity('')
    }
  }

  // Poll active run status
  useEffect(() => {
    if (!activeRunId) return

    const interval = setInterval(async () => {
      try {
        const res = await fetch(`/api/runs/${activeRunId}`)
        if (res.ok) {
          const data = await res.json()
          setRunState(data)

          if (data.status === 'completed' || data.status === 'failed') {
            clearInterval(interval)
            setIsSubmitting(false)
            if (data.status === 'completed') {
              onRunComplete()
            }
          }
        }
      } catch (err) {
        console.error('Polling error:', err)
      }
    }, 2000)

    return () => clearInterval(interval)
  }, [activeRunId, onRunComplete])

  // Trigger Run
  const handleSubmit = async (e) => {
    e.preventDefault()
    setIsSubmitting(true)
    setErrorMessage(null)
    setRunState({ status: 'pending', progress: 'Initializing discovery agent...', leads_found: 0 })

    try {
      const res = await fetch('/api/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          city: selectedCity,
          country_code: selectedCountry,
          count: Number(leadCount),
          min_score: Number(minScore),
        }),
      })

      if (!res.ok) {
        throw new Error(`Server returned ${res.status}`)
      }

      const data = await res.json()
      setActiveRunId(data.run_id)
    } catch (err) {
      setErrorMessage(err.message || 'Failed to start pipeline run')
      setIsSubmitting(false)
    }
  }

  const isRunning = runState?.status === 'pending' || runState?.status === 'running'
  const isCompleted = runState?.status === 'completed'

  return (
    <div style={{ maxWidth: '900px', margin: '0 auto' }}>
      
      {/* Header */}
      <div className="glass-card" style={{ marginBottom: '1.5rem', textAlign: 'center', background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.1), rgba(6, 182, 212, 0.05))' }}>
        <div style={{ width: '48px', height: '48px', borderRadius: '50%', background: 'var(--primary-glow)', border: '1px solid var(--primary)', display: 'flex', alignItems: 'center', justifyCenter: 'center', margin: '0 auto 1rem', color: 'var(--primary)' }}>
          <Cpu size={24} style={{ margin: '12px' }} />
        </div>
        <h2 style={{ fontSize: '1.5rem', fontWeight: 800, marginBottom: '0.4rem' }}>Launch Multi-Agent Lead Pipeline</h2>
        <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem', maxWidth: '600px', margin: '0 auto' }}>
          Execute the 5 LangGraph agents: OSM Business Discovery → PageSpeed & Gemini Vision Audit → Scraper & WHOIS Mining → SMTP Handshake Verification → CSV Export.
        </p>
      </div>

      {/* Configuration Form */}
      <div className="glass-card" style={{ marginBottom: '2rem' }}>
        <form onSubmit={handleSubmit}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1.25rem', marginBottom: '1.5rem' }}>
            
            {/* Target Country */}
            <div className="form-group">
              <label className="form-label" style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <Globe size={15} color="var(--primary)" /> Target Country
              </label>
              <select 
                className="form-select" 
                value={selectedCountry} 
                onChange={handleCountryChange}
                disabled={isRunning}
              >
                {Object.entries(countries).map(([code, name]) => (
                  <option key={code} value={code}>{name} ({code})</option>
                ))}
              </select>
            </div>

            {/* Target City */}
            <div className="form-group">
              <label className="form-label" style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <MapPin size={15} color="var(--accent-cyan)" /> Target City
              </label>
              <select 
                className="form-select" 
                value={selectedCity} 
                onChange={(e) => setSelectedCity(e.target.value)}
                disabled={isRunning}
              >
                {(cities[selectedCountry] || []).map((city) => (
                  <option key={city} value={city}>{city}</option>
                ))}
              </select>
            </div>

            {/* Target Unique Leads (20) */}
            <div className="form-group">
              <label className="form-label">Unique Leads per Run</label>
              <input 
                type="number" 
                className="form-input" 
                value={leadCount} 
                readOnly
                disabled
                style={{ fontFamily: 'var(--font-mono)', opacity: 0.8 }}
              />
              <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>Fixed rule: exactly 20 unique leads</span>
            </div>

            {/* Min Score Threshold */}
            <div className="form-group">
              <label className="form-label">Min Opportunity Score</label>
              <select 
                className="form-select" 
                value={minScore} 
                onChange={(e) => setMinScore(Number(e.target.value))}
                disabled={isRunning}
              >
                <option value={60}>≥ 60 (High Opportunity)</option>
                <option value={40}>≥ 40 (All Opportunities)</option>
                <option value={80}>≥ 80 (Critical Needs Only)</option>
              </select>
            </div>

          </div>

          {errorMessage && (
            <div style={{ background: 'rgba(244,63,94,0.1)', border: '1px solid rgba(244,63,94,0.3)', color: '#fda4af', padding: '0.8rem 1rem', borderRadius: 'var(--radius-md)', marginBottom: '1.25rem', fontSize: '0.875rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <AlertCircle size={16} /> {errorMessage}
            </div>
          )}

          <button 
            type="submit" 
            className="btn btn-primary" 
            style={{ width: '100%', padding: '0.9rem', fontSize: '1rem' }}
            disabled={isRunning || isSubmitting}
          >
            {isRunning ? (
              <>
                <Loader2 size={18} className="spinner" /> Agent Pipeline Running...
              </>
            ) : (
              <>
                <Play size={18} /> Execute Pipeline (20 Leads)
              </>
            )}
          </button>
        </form>
      </div>

      {/* Live Pipeline Monitor */}
      {runState && (
        <div className="glass-card" style={{ border: '1px solid var(--border-highlight)' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
            <h3 style={{ fontSize: '1.1rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              {isRunning ? <Loader2 size={18} className="spinner" color="var(--primary)" /> : <CheckCircle2 size={18} color="var(--accent-emerald)" />}
              Pipeline Progress Monitor
            </h3>
            <span className={`badge ${isCompleted ? 'badge-high' : 'badge-medium'}`}>
              Status: {runState.status?.toUpperCase()}
            </span>
          </div>

          {/* Progress Bar */}
          <div className="progress-bar-bg" style={{ height: '12px' }}>
            <div 
              className="progress-bar-fill" 
              style={{ 
                width: isCompleted ? '100%' : runState.status === 'running' ? '65%' : '20%',
                background: runState.status === 'failed' ? 'var(--accent-rose)' : 'linear-gradient(90deg, var(--primary), var(--accent-cyan))'
              }}
            ></div>
          </div>

          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem', marginBottom: '1.5rem', fontFamily: 'var(--font-mono)' }}>
            &gt; {runState.progress || 'Processing business candidates...'}
          </p>

          {/* Pipeline Step Checklist */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.75rem', marginBottom: '1.5rem' }}>
            <div style={{ padding: '0.6rem 0.8rem', background: 'rgba(0,0,0,0.3)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)', fontSize: '0.8rem' }}>
              <div style={{ color: 'var(--accent-cyan)', fontWeight: 700 }}>1. Discovery</div>
              <div style={{ color: 'var(--text-dim)' }}>OSM Overpass QL</div>
            </div>

            <div style={{ padding: '0.6rem 0.8rem', background: 'rgba(0,0,0,0.3)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)', fontSize: '0.8rem' }}>
              <div style={{ color: 'var(--accent-purple)', fontWeight: 700 }}>2. Audit</div>
              <div style={{ color: 'var(--text-dim)' }}>PageSpeed & Gemini</div>
            </div>

            <div style={{ padding: '0.6rem 0.8rem', background: 'rgba(0,0,0,0.3)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)', fontSize: '0.8rem' }}>
              <div style={{ color: 'var(--accent-amber)', fontWeight: 700 }}>3. Mining</div>
              <div style={{ color: 'var(--text-dim)' }}>Scraper & WHOIS</div>
            </div>

            <div style={{ padding: '0.6rem 0.8rem', background: 'rgba(0,0,0,0.3)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)', fontSize: '0.8rem' }}>
              <div style={{ color: 'var(--accent-emerald)', fontWeight: 700 }}>4. Verify</div>
              <div style={{ color: 'var(--text-dim)' }}>SMTP Handshake</div>
            </div>
          </div>

          {/* Completed Callout */}
          {isCompleted && (
            <div style={{ background: 'rgba(16,185,129,0.1)', border: '1px solid rgba(16,185,129,0.3)', padding: '1.25rem', borderRadius: 'var(--radius-md)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
              <div>
                <h4 style={{ color: '#6ee7b7', fontWeight: 800, fontSize: '1rem', marginBottom: '0.2rem' }}>
                  ✓ Pipeline Completed Successfully!
                </h4>
                <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>
                  Extracted <b>{runState.leads_found || 20}</b> high-potential unique leads and deduplicated against SQLite store.
                </p>
              </div>

              <div style={{ display: 'flex', gap: '0.75rem' }}>
                <a 
                  href="/api/export" 
                  download
                  className="btn btn-primary btn-sm"
                  style={{ background: 'var(--accent-emerald)', color: '#000' }}
                >
                  <FileSpreadsheet size={15} /> Download CSV Report
                </a>

                <button 
                  className="btn btn-secondary btn-sm"
                  onClick={() => onNavigate('leads')}
                >
                  View Leads Explorer <ArrowRight size={15} />
                </button>
              </div>
            </div>
          )}

        </div>
      )}

    </div>
  )
}
