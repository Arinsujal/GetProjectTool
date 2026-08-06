import React, { useState, useMemo } from 'react'
import { 
  Search, 
  Filter, 
  ExternalLink, 
  Download, 
  ChevronLeft, 
  ChevronRight, 
  ShieldCheck, 
  AlertTriangle,
  FileSpreadsheet
} from 'lucide-react'

export default function LeadTable({ leads, onSelectLead, countries, onExport }) {
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedCountry, setSelectedCountry] = useState('')
  const [minScore, setMinScore] = useState(0)
  const [sortBy, setSortBy] = useState('score-desc')
  const [currentPage, setCurrentPage] = useState(1)
  const pageSize = 10

  // Filter & Sort Logic
  const filteredLeads = useMemo(() => {
    return (leads || []).filter((lead) => {
      // Search matches name, city, category, pitch
      const matchSearch = searchTerm === '' || 
        (lead.business_name || '').toLowerCase().includes(searchTerm.toLowerCase()) ||
        (lead.city || '').toLowerCase().includes(searchTerm.toLowerCase()) ||
        (lead.category || '').toLowerCase().includes(searchTerm.toLowerCase()) ||
        (lead.pitch_angle || '').toLowerCase().includes(searchTerm.toLowerCase())

      // Country match
      const matchCountry = !selectedCountry || 
        (lead.country || '').toLowerCase() === selectedCountry.toLowerCase() ||
        (lead.country_code || '').toLowerCase() === selectedCountry.toLowerCase()

      // Min score match
      const matchScore = (lead.opportunity_score || 0) >= minScore

      return matchSearch && matchCountry && matchScore
    }).sort((a, b) => {
      if (sortBy === 'score-desc') return (b.opportunity_score || 0) - (a.opportunity_score || 0)
      if (sortBy === 'score-asc') return (a.opportunity_score || 0) - (b.opportunity_score || 0)
      if (sortBy === 'name-asc') return (a.business_name || '').localeCompare(b.business_name || '')
      if (sortBy === 'perf-asc') return (a.performance_score || 0) - (b.performance_score || 0)
      return 0
    })
  }, [leads, searchTerm, selectedCountry, minScore, sortBy])

  // Pagination
  const totalPages = Math.ceil(filteredLeads.length / pageSize) || 1
  const paginatedLeads = useMemo(() => {
    const start = (currentPage - 1) * pageSize
    return filteredLeads.slice(start, start + pageSize)
  }, [filteredLeads, currentPage])

  return (
    <div>
      {/* Header & Controls Bar */}
      <div className="filters-bar">
        <div className="filter-inputs">
          {/* Search */}
          <div style={{ position: 'relative' }}>
            <Search size={16} color="var(--text-dim)" style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)' }} />
            <input
              type="text"
              className="form-input"
              style={{ paddingLeft: '2.3rem', width: '220px' }}
              placeholder="Search leads, city..."
              value={searchTerm}
              onChange={(e) => { setSearchTerm(e.target.value); setCurrentPage(1); }}
            />
          </div>

          {/* Country Select */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Filter size={16} color="var(--text-dim)" />
            <select
              className="form-select"
              value={selectedCountry}
              onChange={(e) => { setSelectedCountry(e.target.value); setCurrentPage(1); }}
            >
              <option value="">All Countries</option>
              {Object.entries(countries || {}).map(([code, name]) => (
                <option key={code} value={name}>{name} ({code})</option>
              ))}
            </select>
          </div>

          {/* Min Score Slider */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: 'rgba(0,0,0,0.2)', padding: '0.4rem 0.8rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-color)' }}>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Min Score: <b>{minScore}</b></span>
            <input
              type="range"
              min="0"
              max="90"
              step="10"
              value={minScore}
              onChange={(e) => { setMinScore(Number(e.target.value)); setCurrentPage(1); }}
              style={{ accentColor: 'var(--primary)', cursor: 'pointer', width: '90px' }}
            />
          </div>

          {/* Sort By */}
          <select
            className="form-select"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
          >
            <option value="score-desc">Highest Opportunity</option>
            <option value="score-asc">Lowest Opportunity</option>
            <option value="name-asc">Business Name A-Z</option>
            <option value="perf-asc">Lowest Load Speed</option>
          </select>
        </div>

        {/* Quick CSV Export */}
        <button 
          className="btn btn-secondary btn-sm"
          onClick={() => onExport(selectedCountry, minScore)}
        >
          <FileSpreadsheet size={15} color="var(--accent-emerald)" />
          Export CSV ({filteredLeads.length})
        </button>
      </div>

      {/* Leads Table Container */}
      <div className="glass-card" style={{ padding: 0, overflow: 'hidden' }}>
        <div className="table-container">
          <table className="custom-table">
            <thead>
              <tr>
                <th>Business Name</th>
                <th>Location</th>
                <th>Category</th>
                <th>Website Status</th>
                <th>Opportunity Score</th>
                <th>Speed Score</th>
                <th>Verified Owner Contact</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {paginatedLeads.length === 0 ? (
                <tr>
                  <td colSpan="8" style={{ textAlign: 'center', padding: '3rem 1rem' }}>
                    <p style={{ color: 'var(--text-muted)' }}>No leads matching your current filters.</p>
                  </td>
                </tr>
              ) : (
                paginatedLeads.map((lead) => {
                  const score = lead.opportunity_score || 0
                  let badgeClass = 'badge-low'
                  if (score >= 80) badgeClass = 'badge-critical'
                  else if (score >= 60) badgeClass = 'badge-high'
                  else if (score >= 40) badgeClass = 'badge-medium'

                  return (
                    <tr key={lead.id || lead.business_name} onClick={() => onSelectLead(lead)}>
                      <td style={{ fontWeight: 700 }}>{lead.business_name}</td>
                      <td>{lead.city}, {lead.country}</td>
                      <td>
                        <span className="badge" style={{ background: 'rgba(255,255,255,0.06)', color: 'var(--text-muted)' }}>
                          {lead.category || 'Local Business'}
                        </span>
                      </td>
                      <td>
                        {lead.has_website ? (
                          <a 
                            href={lead.website} 
                            target="_blank" 
                            rel="noopener noreferrer" 
                            onClick={(e) => e.stopPropagation()}
                            style={{ color: 'var(--accent-cyan)', textDecoration: 'none', display: 'inline-flex', alignItems: 'center', gap: '0.2rem', fontSize: '0.8rem' }}
                          >
                            <ExternalLink size={12} /> {lead.website?.replace(/^https?:\/\//, '').substring(0, 22)}...
                          </a>
                        ) : (
                          <span style={{ color: 'var(--accent-rose)', fontWeight: 700, fontSize: '0.8rem', display: 'inline-flex', alignItems: 'center', gap: '0.2rem' }}>
                            <AlertTriangle size={13} /> NO WEBSITE
                          </span>
                        )}
                      </td>
                      <td>
                        <span className={`badge ${badgeClass}`}>{score} / 100</span>
                      </td>
                      <td>
                        {lead.has_website ? (
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', color: (lead.performance_score || 0) < 50 ? '#fda4af' : '#67e8f9' }}>
                            {lead.performance_score || 0}%
                          </span>
                        ) : (
                          <span style={{ color: 'var(--text-dim)' }}>N/A</span>
                        )}
                      </td>
                      <td>
                        {lead.owner_email ? (
                          <div>
                            <div style={{ color: 'var(--accent-emerald)', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                              <ShieldCheck size={13} /> {lead.owner_email}
                            </div>
                            <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>
                              Confidence: {lead.email_confidence || '80%'}
                            </div>
                          </div>
                        ) : (
                          <span style={{ color: 'var(--text-dim)', fontSize: '0.8rem' }}>No email found</span>
                        )}
                      </td>
                      <td>
                        <button className="btn btn-secondary btn-sm" onClick={(e) => { e.stopPropagation(); onSelectLead(lead); }}>
                          Inspect
                        </button>
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Footer */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '1rem 1.5rem', background: 'rgba(0,0,0,0.2)', borderTop: '1px solid var(--border-color)' }}>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            Showing <b>{paginatedLeads.length}</b> of <b>{filteredLeads.length}</b> qualifying leads
          </span>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <button
              className="btn btn-secondary btn-sm"
              disabled={currentPage === 1}
              onClick={() => setCurrentPage((p) => Math.max(p - 1, 1))}
            >
              <ChevronLeft size={14} /> Prev
            </button>

            <span style={{ fontSize: '0.85rem', color: 'var(--text-main)', padding: '0 0.5rem' }}>
              Page {currentPage} of {totalPages}
            </span>

            <button
              className="btn btn-secondary btn-sm"
              disabled={currentPage >= totalPages}
              onClick={() => setCurrentPage((p) => Math.min(p + 1, totalPages))}
            >
              Next <ChevronRight size={14} />
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
