import React, { useState, useEffect } from 'react'
import { 
  FileSpreadsheet, 
  Download, 
  History, 
  CheckCircle2, 
  Clock, 
  Filter, 
  Globe, 
  Flame,
  AlertCircle
} from 'lucide-react'

export default function ExportPanel({ countries }) {
  const [runs, setRuns] = useState([])
  const [loading, setLoading] = useState(true)
  const [selectedCountry, setSelectedCountry] = useState('')
  const [minScore, setMinScore] = useState(0)

  useEffect(() => {
    fetchRuns()
  }, [])

  const fetchRuns = async () => {
    try {
      setLoading(true)
      const res = await fetch('/api/runs')
      if (res.ok) {
        const data = await res.json()
        setRuns(data || [])
      }
    } catch (err) {
      console.error('Failed to fetch runs:', err)
    } finally {
      setLoading(false)
    }
  }

  const handleExportCSV = () => {
    let url = '/api/export?'
    const params = new URLSearchParams()
    if (selectedCountry) params.append('country', selectedCountry)
    if (minScore > 0) params.append('min_score', minScore)

    window.location.href = url + params.toString()
  }

  return (
    <div>
      {/* Exporter Form */}
      <div className="glass-card" style={{ marginBottom: '2rem', background: 'linear-gradient(135deg, rgba(16, 185, 129, 0.08), rgba(99, 102, 241, 0.05))', border: '1px solid rgba(16, 185, 129, 0.2)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1.25rem' }}>
          <div style={{ padding: '0.6rem', background: 'rgba(16, 185, 129, 0.15)', borderRadius: 'var(--radius-md)', color: 'var(--accent-emerald)' }}>
            <FileSpreadsheet size={22} />
          </div>
          <div>
            <h3 style={{ fontSize: '1.2rem', fontWeight: 800 }}>Custom CSV Export Tool</h3>
            <p style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>
              Export all stored leads matching your desired country and opportunity score threshold into timestamped CSV format.
            </p>
          </div>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1rem', alignItems: 'center' }}>
          {/* Country Filter */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Globe size={16} color="var(--text-dim)" />
            <select
              className="form-select"
              value={selectedCountry}
              onChange={(e) => setSelectedCountry(e.target.value)}
            >
              <option value="">All Target Countries</option>
              {Object.entries(countries || {}).map(([code, name]) => (
                <option key={code} value={name}>{name} ({code})</option>
              ))}
            </select>
          </div>

          {/* Min Score Filter */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Flame size={16} color="var(--text-dim)" />
            <select
              className="form-select"
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
            >
              <option value={0}>All Scores (≥ 0)</option>
              <option value={60}>High Potential Only (≥ 60)</option>
              <option value={80}>Critical Opportunity (≥ 80)</option>
            </select>
          </div>

          <button className="btn btn-primary" onClick={handleExportCSV} style={{ background: 'linear-gradient(135deg, var(--accent-emerald), #059669)', border: 'none', color: '#fff' }}>
            <Download size={16} /> Download CSV Export
          </button>
        </div>
      </div>

      {/* History of Pipeline Runs */}
      <div className="glass-card">
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.25rem' }}>
          <h3 style={{ fontSize: '1.1rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <History size={18} color="var(--primary)" />
            Pipeline Run History & Deduplication Audit
          </h3>
          <button className="btn btn-secondary btn-sm" onClick={fetchRuns}>
            Refresh Runs
          </button>
        </div>

        {loading ? (
          <div className="empty-state" style={{ padding: '2rem' }}>
            <div className="spinner" style={{ margin: '0 auto 0.5rem' }}></div>
            <p>Loading run execution history...</p>
          </div>
        ) : runs.length === 0 ? (
          <div className="empty-state" style={{ padding: '2rem' }}>
            <Clock size={36} color="var(--text-dim)" style={{ marginBottom: '0.5rem' }} />
            <p>No historical runs found in database.</p>
          </div>
        ) : (
          <div className="table-container">
            <table className="custom-table">
              <thead>
                <tr>
                  <th>Run ID</th>
                  <th>Target City / Country</th>
                  <th>Execution Status</th>
                  <th>Leads Discovered</th>
                  <th>Timestamp</th>
                  <th>Export</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r, idx) => (
                  <tr key={r.run_id || idx}>
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', color: 'var(--accent-cyan)' }}>
                      {(r.run_id || `run_${idx}`).substring(0, 16)}...
                    </td>
                    <td>{r.city || 'Automated'}, {r.country || 'Target Market'}</td>
                    <td>
                      <span className="badge badge-high" style={{ textTransform: 'uppercase' }}>
                        {r.status || 'Completed'}
                      </span>
                    </td>
                    <td style={{ fontWeight: 700 }}>{r.leads_found || 20} leads</td>
                    <td style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>{r.timestamp || r.created_at || 'Recent'}</td>
                    <td>
                      <button className="btn btn-secondary btn-sm" onClick={handleExportCSV}>
                        <Download size={13} /> CSV
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
