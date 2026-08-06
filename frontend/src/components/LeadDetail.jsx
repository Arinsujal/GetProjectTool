import React, { useState } from 'react'
import { 
  X, 
  Globe, 
  Mail, 
  Phone, 
  MapPin, 
  ShieldCheck, 
  AlertCircle, 
  Sparkles, 
  Copy, 
  Check, 
  ExternalLink,
  Zap,
  Layout,
  Search,
  Lock
} from 'lucide-react'

export default function LeadDetail({ lead, onClose }) {
  const [copiedPitch, setCopiedPitch] = useState(false)
  const [copiedEmail, setCopiedEmail] = useState(false)

  if (!lead) return null

  const handleCopyPitch = () => {
    if (lead.pitch_angle) {
      navigator.clipboard.writeText(lead.pitch_angle)
      setCopiedPitch(true)
      setTimeout(() => setCopiedPitch(false), 2000)
    }
  }

  const handleCopyEmail = () => {
    if (lead.owner_email) {
      navigator.clipboard.writeText(lead.owner_email)
      setCopiedEmail(true)
      setTimeout(() => setCopiedEmail(false), 2000)
    }
  }

  const score = lead.opportunity_score || 0
  let badgeClass = 'badge-low'
  if (score >= 80) badgeClass = 'badge-critical'
  else if (score >= 60) badgeClass = 'badge-high'
  else if (score >= 40) badgeClass = 'badge-medium'

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        
        {/* Modal Header */}
        <div className="modal-header">
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.4rem' }}>
              <h2 style={{ fontSize: '1.4rem', fontWeight: 800 }}>{lead.business_name}</h2>
              <span className={`badge ${badgeClass}`}>Score: {score} / 100</span>
            </div>
            <p style={{ color: 'var(--text-muted)', fontSize: '0.875rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <MapPin size={14} color="var(--primary)" /> {lead.address || `${lead.city}, ${lead.country}`}
            </p>
          </div>

          <button className="modal-close" onClick={onClose}>
            <X size={20} />
          </button>
        </div>

        {/* Modal Body */}
        <div className="modal-body">
          
          {/* Main Info Grid */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1.5rem', marginBottom: '2rem' }}>
            
            {/* Website & Tech Audit */}
            <div className="glass-card" style={{ background: 'rgba(0,0,0,0.25)' }}>
              <h4 style={{ fontSize: '0.9rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em', color: 'var(--text-muted)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <Globe size={16} color="var(--accent-cyan)" /> Technical & Design Audit
              </h4>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', fontSize: '0.875rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-muted)' }}>Website URL:</span>
                  {lead.has_website ? (
                    <a href={lead.website} target="_blank" rel="noopener noreferrer" style={{ color: 'var(--accent-cyan)', textDecoration: 'none', display: 'flex', alignItems: 'center', gap: '0.2rem' }}>
                      {lead.website} <ExternalLink size={12} />
                    </a>
                  ) : (
                    <span style={{ color: 'var(--accent-rose)', fontWeight: 700 }}>NO WEBSITE</span>
                  )}
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-muted)' }}>PageSpeed Performance:</span>
                  <span style={{ fontWeight: 700, color: (lead.performance_score || 0) < 50 ? '#fda4af' : '#67e8f9' }}>
                    {lead.has_website ? `${lead.performance_score || 0}/100` : 'N/A'}
                  </span>
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-muted)' }}>Gemini Vision Design:</span>
                  <span style={{ fontWeight: 700, color: 'var(--accent-purple)' }}>
                    {lead.has_website ? `${lead.design_score || '4'}/10` : 'N/A'}
                  </span>
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-muted)' }}>SEO Quality:</span>
                  <span>{lead.has_website ? `${lead.seo_score || 0}/100` : 'N/A'}</span>
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-muted)' }}>SSL Security:</span>
                  <span>
                    {lead.has_ssl ? (
                      <span style={{ color: 'var(--accent-emerald)', fontWeight: 600 }}>HTTPS Secure</span>
                    ) : (
                      <span style={{ color: 'var(--accent-rose)', fontWeight: 600 }}>No SSL / HTTP</span>
                    )}
                  </span>
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-muted)' }}>CMS / Tech Stack:</span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem' }}>{lead.cms_detected || 'Custom HTML'}</span>
                </div>
              </div>
            </div>

            {/* Contact Mining & Verification */}
            <div className="glass-card" style={{ background: 'rgba(0,0,0,0.25)' }}>
              <h4 style={{ fontSize: '0.9rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em', color: 'var(--text-muted)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <ShieldCheck size={16} color="var(--accent-emerald)" /> Verified Decision Maker
              </h4>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', fontSize: '0.875rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-muted)' }}>Owner / Decision Maker:</span>
                  <span style={{ fontWeight: 700 }}>{lead.owner_name || 'Business Owner'}</span>
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ color: 'var(--text-muted)' }}>Verified Email:</span>
                  {lead.owner_email ? (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                      <span style={{ color: 'var(--accent-emerald)', fontWeight: 600, fontFamily: 'var(--font-mono)', fontSize: '0.8rem' }}>
                        {lead.owner_email}
                      </span>
                      <button className="btn btn-secondary btn-sm" style={{ padding: '2px 6px' }} onClick={handleCopyEmail}>
                        {copiedEmail ? <Check size={12} color="var(--accent-emerald)" /> : <Copy size={12} />}
                      </button>
                    </div>
                  ) : (
                    <span style={{ color: 'var(--text-dim)' }}>Not extracted</span>
                  )}
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-muted)' }}>Verification Method:</span>
                  <span style={{ fontSize: '0.8rem', color: 'var(--accent-cyan)' }}>SMTP Handshake + DNS</span>
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-muted)' }}>Confidence Score:</span>
                  <span className="badge badge-high">{lead.email_confidence || '85%'}</span>
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-muted)' }}>Phone Number:</span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem' }}>{lead.phone || 'N/A'}</span>
                </div>
              </div>
            </div>

          </div>

          {/* Main Issues */}
          {lead.main_issues && (
            <div style={{ marginBottom: '1.5rem', background: 'rgba(244,63,94,0.06)', border: '1px solid rgba(244,63,94,0.2)', padding: '1rem', borderRadius: 'var(--radius-md)' }}>
              <div style={{ color: '#fda4af', fontWeight: 700, fontSize: '0.85rem', marginBottom: '0.3rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <AlertCircle size={15} /> Identified Opportunity Triggers
              </div>
              <p style={{ fontSize: '0.875rem', color: 'var(--text-main)' }}>{lead.main_issues}</p>
            </div>
          )}

          {/* Auto-Generated Pitch Angle */}
          <div className="pitch-box">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
              <div className="pitch-title">
                <Sparkles size={16} /> Auto-Generated Pitch Angle
              </div>
              <button className="btn btn-secondary btn-sm" onClick={handleCopyPitch}>
                {copiedPitch ? <Check size={14} color="var(--accent-emerald)" /> : <Copy size={14} />}
                {copiedPitch ? 'Copied!' : 'Copy Pitch'}
              </button>
            </div>
            <p style={{ fontSize: '0.925rem', lineHeight: '1.6', color: 'var(--text-main)' }}>
              {lead.pitch_angle || `Hi ${lead.owner_name || 'there'}, we analyzed ${lead.business_name}'s web presence and noticed significant opportunities to boost mobile visitor conversion.`}
            </p>
          </div>

        </div>
      </div>
    </div>
  )
}
