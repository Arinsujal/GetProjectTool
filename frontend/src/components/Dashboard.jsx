import React from 'react'
import { 
  Users, 
  TrendingUp, 
  Flame, 
  Globe, 
  Play, 
  ArrowRight, 
  AlertCircle,
  ExternalLink,
  ShieldCheck
} from 'lucide-react'

export default function Dashboard({ stats, leads, onNavigate, onSelectLead, loading }) {
  if (loading) {
    return (
      <div className="empty-state">
        <div className="spinner" style={{ margin: '0 auto 1rem' }}></div>
        <p>Loading GetProject Dashboard analytics...</p>
      </div>
    )
  }

  const {
    total_leads = 0,
    avg_opportunity_score = 0.0,
    high_priority = 0,
    leads_by_country = {},
    score_distribution = { critical: 0, high: 0, medium: 0, low: 0 }
  } = stats || {}

  const countryCount = Object.keys(leads_by_country).length
  const topLeads = [...(leads || [])]
    .sort((a, b) => (b.opportunity_score || 0) - (a.opportunity_score || 0))
    .slice(0, 5)

  return (
    <div>
      {/* Top Metric Cards */}
      <div className="stat-grid">
        <div className="glass-card stat-card">
          <div className="stat-header">
            <span className="stat-title">Total Qualified Leads</span>
            <div className="stat-icon" style={{ color: 'var(--primary)' }}>
              <Users size={20} />
            </div>
          </div>
          <div className="stat-value">{total_leads}</div>
          <div className="stat-subtitle">Stored in local SQLite database</div>
        </div>

        <div className="glass-card stat-card">
          <div className="stat-header">
            <span className="stat-title">Avg Opportunity Score</span>
            <div className="stat-icon" style={{ color: 'var(--accent-cyan)' }}>
              <TrendingUp size={20} />
            </div>
          </div>
          <div className="stat-value">{avg_opportunity_score} <span style={{ fontSize: '0.9rem', color: 'var(--text-muted)' }}>/ 100</span></div>
          <div className="stat-subtitle">High score = Urgent redesign / website need</div>
        </div>

        <div className="glass-card stat-card">
          <div className="stat-header">
            <span className="stat-title">Critical Opportunities</span>
            <div className="stat-icon" style={{ color: 'var(--accent-rose)' }}>
              <Flame size={20} />
            </div>
          </div>
          <div className="stat-value" style={{ color: '#fda4af' }}>{high_priority}</div>
          <div className="stat-subtitle">Score ≥ 80 (No website or severe issues)</div>
        </div>

        <div className="glass-card stat-card">
          <div className="stat-header">
            <span className="stat-title">Target Markets</span>
            <div className="stat-icon" style={{ color: 'var(--accent-purple)' }}>
              <Globe size={20} />
            </div>
          </div>
          <div className="stat-value">{countryCount}</div>
          <div className="stat-subtitle">US, UK, AU, CA, IN regions</div>
        </div>
      </div>

      {/* Main Grid: Distribution & Quick Action */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.5rem', marginBottom: '2rem' }}>
        
        {/* Score Distribution Card */}
        <div className="glass-card">
          <h3 style={{ fontSize: '1.05rem', fontWeight: 700, marginBottom: '1.25rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Flame size={18} color="var(--accent-amber)" />
            Lead Opportunity Breakdown
          </h3>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', marginBottom: '0.35rem' }}>
                <span style={{ color: '#fda4af', fontWeight: 600 }}>Critical Opportunity (80–100)</span>
                <span className="badge badge-critical">{score_distribution.critical}</span>
              </div>
              <div className="progress-bar-bg">
                <div className="progress-bar-fill" style={{ width: `${total_leads ? (score_distribution.critical / total_leads) * 100 : 0}%`, background: 'var(--accent-rose)' }}></div>
              </div>
            </div>

            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', marginBottom: '0.35rem' }}>
                <span style={{ color: '#fde047', fontWeight: 600 }}>High Opportunity (60–79)</span>
                <span className="badge badge-high">{score_distribution.high}</span>
              </div>
              <div className="progress-bar-bg">
                <div className="progress-bar-fill" style={{ width: `${total_leads ? (score_distribution.high / total_leads) * 100 : 0}%`, background: 'var(--accent-amber)' }}></div>
              </div>
            </div>

            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', marginBottom: '0.35rem' }}>
                <span style={{ color: '#67e8f9', fontWeight: 600 }}>Medium Opportunity (40–59)</span>
                <span className="badge badge-medium">{score_distribution.medium}</span>
              </div>
              <div className="progress-bar-bg">
                <div className="progress-bar-fill" style={{ width: `${total_leads ? (score_distribution.medium / total_leads) * 100 : 0}%`, background: 'var(--accent-cyan)' }}></div>
              </div>
            </div>
          </div>
        </div>

        {/* Quick Launch Callout */}
        <div className="glass-card" style={{ background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.15), rgba(139, 92, 246, 0.08))', border: '1px solid var(--border-highlight)', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div className="badge badge-high" style={{ marginBottom: '1rem' }}>100% Free Pipeline</div>
            <h3 style={{ fontSize: '1.25rem', fontWeight: 800, marginBottom: '0.5rem' }}>Run Lead Pipeline</h3>
            <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)', marginBottom: '1.5rem' }}>
              Discover 20 fresh, unique business leads with OSM Overpass, PageSpeed API, Gemini Vision design scoring, and SMTP handshake email verification.
            </p>
          </div>
          <div>
            <button className="btn btn-primary" onClick={() => onNavigate('run')} style={{ width: '100%' }}>
              <Play size={16} /> Launch 20 Lead Run <ArrowRight size={16} />
            </button>
          </div>
        </div>
      </div>

      {/* Top 5 Opportunity Leads Table Preview */}
      <div className="glass-card">
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.25rem' }}>
          <h3 style={{ fontSize: '1.05rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <TrendingUp size={18} color="var(--primary)" />
            Top Opportunity Leads
          </h3>
          <button className="btn btn-secondary btn-sm" onClick={() => onNavigate('leads')}>
            View All Leads <ArrowRight size={14} />
          </button>
        </div>

        {topLeads.length === 0 ? (
          <div className="empty-state" style={{ padding: '2rem' }}>
            <AlertCircle size={36} color="var(--text-dim)" style={{ marginBottom: '0.5rem' }} />
            <p>No leads found in database yet. Run the pipeline to discover high-potential leads!</p>
          </div>
        ) : (
          <div className="table-container">
            <table className="custom-table">
              <thead>
                <tr>
                  <th>Business Name</th>
                  <th>Location</th>
                  <th>Website Status</th>
                  <th>Opportunity Score</th>
                  <th>Verified Contact</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {topLeads.map((lead) => {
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
                        {lead.has_website ? (
                          <span style={{ color: 'var(--accent-cyan)', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                            <ExternalLink size={12} /> {lead.website?.replace(/^https?:\/\//, '')}
                          </span>
                        ) : (
                          <span style={{ color: 'var(--accent-rose)', fontSize: '0.8rem', fontWeight: 700 }}>
                            ❌ NO WEBSITE
                          </span>
                        )}
                      </td>
                      <td>
                        <span className={`badge ${badgeClass}`}>{score} / 100</span>
                      </td>
                      <td>
                        {lead.owner_email ? (
                          <span style={{ color: 'var(--accent-emerald)', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                            <ShieldCheck size={14} /> {lead.owner_email} ({lead.email_confidence || '80%'})
                          </span>
                        ) : (
                          <span style={{ color: 'var(--text-dim)', fontSize: '0.8rem' }}>None found</span>
                        )}
                      </td>
                      <td>
                        <button className="btn btn-secondary btn-sm" onClick={(e) => { e.stopPropagation(); onSelectLead(lead); }}>
                          Inspect
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
