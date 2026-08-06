import React, { useState, useEffect, useCallback } from 'react'
import { 
  BarChart3, 
  Users, 
  Play, 
  FileSpreadsheet, 
  Cpu, 
  RefreshCw, 
  AlertCircle,
  ShieldCheck
} from 'lucide-react'

import Dashboard from './components/Dashboard'
import LeadTable from './components/LeadTable'
import LeadDetail from './components/LeadDetail'
import RunPipeline from './components/RunPipeline'
import ExportPanel from './components/ExportPanel'

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard') // 'dashboard' | 'leads' | 'run' | 'export'
  const [backendOnline, setBackendOnline] = useState(false)
  const [loading, setLoading] = useState(true)

  const [stats, setStats] = useState(null)
  const [leads, setLeads] = useState([])
  const [countriesData, setCountriesData] = useState({ countries: {}, cities: {} })
  const [selectedLead, setSelectedLead] = useState(null)
  const [errorMsg, setErrorMsg] = useState(null)

  // Check backend health & fetch initial data
  const fetchData = useCallback(async () => {
    setLoading(true)
    setErrorMsg(null)
    try {
      // 1. Health check
      const healthRes = await fetch('/api/')
      if (healthRes.ok) {
        setBackendOnline(true)
      } else {
        setBackendOnline(false)
      }

      // 2. Fetch stats
      const statsRes = await fetch('/api/stats')
      if (statsRes.ok) {
        const statsData = await statsRes.json()
        setStats(statsData)
      }

      // 3. Fetch leads
      const leadsRes = await fetch('/api/leads?limit=200')
      if (leadsRes.ok) {
        const leadsData = await leadsRes.json()
        setLeads(leadsData.leads || [])
      }

      // 4. Fetch countries & cities
      const countriesRes = await fetch('/api/countries')
      if (countriesRes.ok) {
        const cData = await countriesRes.json()
        setCountriesData(cData)
      }

    } catch (err) {
      console.warn('API Connection notice:', err)
      setBackendOnline(false)
      setErrorMsg('FastAPI backend server offline or unreachable on http://localhost:8000')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchData()
  }, [fetchData])

  // Trigger CSV export download
  const handleExportCSV = (country = '', minScore = 0) => {
    let url = '/api/export?'
    const params = new URLSearchParams()
    if (country) params.append('country', country)
    if (minScore > 0) params.append('min_score', minScore)

    window.location.href = url + params.toString()
  }

  return (
    <div className="app-container">
      
      {/* Header Bar */}
      <header className="app-header">
        <div className="brand">
          <div className="brand-icon">
            <Cpu size={24} />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span className="brand-title">GetProject</span>
              <span className="brand-tag">Free Lead Engine</span>
            </div>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              100% Free API Stack • 20 Unique Leads Per Run
            </span>
          </div>
        </div>

        {/* Nav Tabs */}
        <nav className="nav-links">
          <button 
            className={`nav-btn ${activeTab === 'dashboard' ? 'active' : ''}`}
            onClick={() => setActiveTab('dashboard')}
          >
            <BarChart3 size={17} /> Dashboard
          </button>

          <button 
            className={`nav-btn ${activeTab === 'leads' ? 'active' : ''}`}
            onClick={() => setActiveTab('leads')}
          >
            <Users size={17} /> Leads Explorer ({leads.length})
          </button>

          <button 
            className={`nav-btn ${activeTab === 'run' ? 'active' : ''}`}
            onClick={() => setActiveTab('run')}
          >
            <Play size={17} /> Run Pipeline
          </button>

          <button 
            className={`nav-btn ${activeTab === 'export' ? 'active' : ''}`}
            onClick={() => setActiveTab('export')}
          >
            <FileSpreadsheet size={17} /> History & Export
          </button>
        </nav>

        {/* Backend Status Indicator */}
        <div className="header-status">
          <div className={`status-dot ${backendOnline ? 'online' : ''}`}></div>
          <span>{backendOnline ? 'Backend Connected' : 'Offline / Dev'}</span>
          <button className="btn btn-secondary btn-sm" style={{ padding: '2px 6px', border: 'none' }} onClick={fetchData} title="Refresh data">
            <RefreshCw size={13} />
          </button>
        </div>
      </header>

      {/* Offline Alert Banner */}
      {!backendOnline && (
        <div style={{ background: 'rgba(245,158,11,0.12)', border: '1px solid rgba(245,158,11,0.3)', color: '#fde047', padding: '0.75rem 1.25rem', borderRadius: 'var(--radius-md)', marginBottom: '1.5rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.875rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <AlertCircle size={18} />
            <span>FastAPI Server on <code>http://localhost:8000</code> is offline. Run <code>python -m backend.api.main</code> to connect live pipeline.</span>
          </div>
          <button className="btn btn-secondary btn-sm" onClick={fetchData}>Retry Connection</button>
        </div>
      )}

      {/* Main Content Body */}
      <main style={{ flex: 1 }}>
        {activeTab === 'dashboard' && (
          <Dashboard 
            stats={stats} 
            leads={leads} 
            loading={loading}
            onNavigate={(tab) => setActiveTab(tab)} 
            onSelectLead={(lead) => setSelectedLead(lead)} 
          />
        )}

        {activeTab === 'leads' && (
          <LeadTable 
            leads={leads} 
            countries={countriesData.countries}
            onSelectLead={(lead) => setSelectedLead(lead)}
            onExport={handleExportCSV}
          />
        )}

        {activeTab === 'run' && (
          <RunPipeline 
            countriesData={countriesData} 
            onRunComplete={fetchData}
            onNavigate={(tab) => setActiveTab(tab)}
          />
        )}

        {activeTab === 'export' && (
          <ExportPanel 
            countries={countriesData.countries} 
          />
        )}
      </main>

      {/* Lead Detail Modal */}
      {selectedLead && (
        <LeadDetail 
          lead={selectedLead} 
          onClose={() => setSelectedLead(null)} 
        />
      )}

      {/* Footer */}
      <footer style={{ marginTop: '3rem', paddingTop: '1.5rem', borderTop: '1px solid var(--border-color)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.8rem', color: 'var(--text-dim)' }}>
        <div>
          GetProject Lead Generation System • OpenStreetMap + PageSpeed + Gemini Vision + SMTP Handshake
        </div>
        <div style={{ display: 'flex', gap: '1rem' }}>
          <span>Deduplication: SQLite</span>
          <span>Target Markets: US, GB, AU, CA, IN</span>
        </div>
      </footer>

    </div>
  )
}
