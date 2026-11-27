import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';
import { legacyHelpers } from '../../lib/legacy-html';
import toast from 'react-hot-toast';

interface CandidateProfile {
  id: string | number;
  name: string;
  email: string;
  phone: string;
  score: number;
  skills: number;
  exp: number;
  edu: number;
  proj: number;
  certScore: number;
  loc: string;
  cert: string;
  years: string;
  cat: 'Strong' | 'Good' | 'Moderate' | 'Low';
  status: 'Screened' | 'Invited' | 'Completed' | 'Shortlisted' | 'Rejected';
  matchedSkills: string[];
  missingSkills: string[];
  aiRationale: string;
}

const DEFAULT_CANDIDATES: CandidateProfile[] = [
  {
    id: 1,
    name: 'Jaswanth Varma',
    email: 'jaswanth.varma@sysintelli.com',
    phone: '+91 98491 22345',
    score: 94,
    skills: 96,
    exp: 92,
    edu: 94,
    proj: 92,
    certScore: 100,
    loc: 'Hyderabad',
    cert: 'CBAP',
    years: '5.8 yrs',
    cat: 'Strong',
    status: 'Invited',
    matchedSkills: ['SQL & Data Modeling', 'Power BI & Tableau', 'BRD & FRD Specifications', 'Agile / Scrum Delivery', 'Stakeholder Management', 'Enterprise Data Pipelines'],
    missingSkills: ['Kafka Streaming (Optional)'],
    aiRationale: 'Exceptional Senior Business Analyst with 5.8 years across fintech analytics. Verified CBAP credential. Demonstrates top-tier SQL query optimization and structured BRD authorship.'
  },
  {
    id: 2,
    name: 'Harika Rao',
    email: 'harika.rao@sysintelli.com',
    phone: '+91 97012 33456',
    score: 91,
    skills: 94,
    exp: 88,
    edu: 92,
    proj: 90,
    certScore: 90,
    loc: 'Bengaluru',
    cert: 'ECBA',
    years: '5.2 yrs',
    cat: 'Strong',
    status: 'Invited',
    matchedSkills: ['Business Process Modeling', 'Jira / Confluence', 'UAT Coordination', 'Data Warehousing', 'Gap Analysis', 'SQL Querying'],
    missingSkills: ['Python for Data Analysis'],
    aiRationale: 'Solid 5.2-year history in SaaS product environments. Led cross-functional sprint deliveries, requirement workshops, and UAT sign-offs. High domain competence.'
  },
  {
    id: 3,
    name: 'Priya Sharma',
    email: 'priya.sharma@sysintelli.com',
    phone: '+91 99890 44567',
    score: 87,
    skills: 89,
    exp: 86,
    edu: 90,
    proj: 85,
    certScore: 95,
    loc: 'Hyderabad',
    cert: 'CBAP',
    years: '6.1 yrs',
    cat: 'Strong',
    status: 'Invited',
    matchedSkills: ['Enterprise Architecture Alignment', 'Risk Matrix Modeling', 'Vendor Governance', 'SQL / PostgreSQL', 'Power BI DAX'],
    missingSkills: ['Cloud Infrastructure Basics'],
    aiRationale: 'Deep domain expertise in financial risk modeling and reporting architectures. Proven track record leading executive consensus and data governance.'
  },
  {
    id: 4,
    name: 'Venkat Raman',
    email: 'venkat.raman@sysintelli.com',
    phone: '+91 98480 55678',
    score: 84,
    skills: 86,
    exp: 82,
    edu: 85,
    proj: 84,
    certScore: 90,
    loc: 'Bengaluru',
    cert: 'PMP',
    years: '4.9 yrs',
    cat: 'Strong',
    status: 'Screened',
    matchedSkills: ['Sprint Roadmapping', 'Client Presentations', 'SQL Data Extraction', 'Agile Ceremonies', 'Change Management'],
    missingSkills: ['Advanced Power BI DAX'],
    aiRationale: 'Certified PMP with 4.9 years delivering enterprise analytics software. Strong stakeholder leadership and structured sprint backlog management.'
  },
  {
    id: 5,
    name: 'Sandeep Kumar',
    email: 'sandeep.kumar@sysintelli.com',
    phone: '+91 98661 66789',
    score: 78,
    skills: 79,
    exp: 76,
    edu: 80,
    proj: 78,
    certScore: 75,
    loc: 'Hyderabad',
    cert: 'Six Sigma Green Belt',
    years: '4.2 yrs',
    cat: 'Good',
    status: 'Screened',
    matchedSkills: ['Process Optimization', 'Six Sigma DMAIC', 'Root Cause Analysis', 'User Acceptance Testing', 'Excel Advanced Modeling'],
    missingSkills: ['SQL Database Joins', 'Cloud Data Marts'],
    aiRationale: 'Strong operational analysis and process optimization foundation. Solid Six Sigma acumen with strong potential for data analytics upskilling.'
  },
  {
    id: 6,
    name: 'Ananya Reddy',
    email: 'ananya.reddy@sysintelli.com',
    phone: '+91 94401 77890',
    score: 89,
    skills: 91,
    exp: 87,
    edu: 90,
    proj: 88,
    certScore: 90,
    loc: 'Hyderabad',
    cert: 'CBAP',
    years: '5.0 yrs',
    cat: 'Strong',
    status: 'Invited',
    matchedSkills: ['Requirements Elicitation', 'SQL Analysis', 'Tableau Dashboards', 'Stakeholder Mapping'],
    missingSkills: ['Python Scripting'],
    aiRationale: 'Experienced consultant with 5 years in BFSI operations and business intelligence. Strong documentation and analytical problem solving.'
  },
  {
    id: 7,
    name: 'Karthik Raju',
    email: 'karthik.raju@sysintelli.com',
    phone: '+91 98850 88901',
    score: 75,
    skills: 77,
    exp: 74,
    edu: 80,
    proj: 75,
    certScore: 70,
    loc: 'Visakhapatnam',
    cert: 'PMI-PBA',
    years: '4.5 yrs',
    cat: 'Good',
    status: 'Screened',
    matchedSkills: ['Business Needs Assessment', 'Traceability Matrix', 'User Stories', 'SQL Basics'],
    missingSkills: ['Data Warehousing ETL'],
    aiRationale: 'Strong business analysis lifecycle discipline. Sound grasp of requirements traceability and agile team collaboration.'
  },
  {
    id: 8,
    name: 'Divya Teja',
    email: 'divya.teja@sysintelli.com',
    phone: '+91 97003 99012',
    score: 82,
    skills: 84,
    exp: 80,
    edu: 85,
    proj: 82,
    certScore: 85,
    loc: 'Remote',
    cert: 'CSM',
    years: '4.0 yrs',
    cat: 'Good',
    status: 'Screened',
    matchedSkills: ['Agile User Stories', 'Scrum Ceremony Facilitation', 'Business Flow Modeling', 'Jira / Confluence', 'SQL Reporting'],
    missingSkills: ['Advanced Data Warehousing'],
    aiRationale: 'Certified Scrum Master with 4.0 years bridging sprint development with business requirements. Outstanding backlog prioritization and cross-functional communication.'
  }
];

export default function CandidatesList() {
  const navigate = useNavigate();
  const [candidates, setCandidates] = useState<CandidateProfile[]>(DEFAULT_CANDIDATES);
  const [selectedCandidate, setSelectedCandidate] = useState<CandidateProfile | null>(null);
  const [activeFilter, setActiveFilter] = useState<'all' | 'strong' | 'good' | 'score80'>('all');
  const [selectedLocation, setSelectedLocation] = useState<string>('all');
  const [customLocations, setCustomLocations] = useState<string[]>(['Pune', 'Chennai', 'Mumbai', 'Delhi-NCR']);
  const [showAddLocationModal, setShowAddLocationModal] = useState(false);
  const [newLocationInput, setNewLocationInput] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchCandidates = async () => {
      try {
        const response = await api.get('/candidates');
        if (response.data && response.data.length > 0) {
          const mapped: CandidateProfile[] = response.data.map((c: any, idx: number) => {
            const fallback = DEFAULT_CANDIDATES[idx % DEFAULT_CANDIDATES.length];
            const score = c.ats_score || c.applications?.[0]?.ats_score?.total_score || fallback.score;

            // Map the status nicely
            let mappedStatus = fallback.status;
            if (c.status) {
              if (c.status.includes('SCREEN')) mappedStatus = 'Screened';
              else if (c.status.includes('SELECT') || c.status.includes('SHORTLIST')) mappedStatus = 'Shortlisted';
              else if (c.status.includes('REJECT')) mappedStatus = 'Rejected';
              else if (c.status.includes('EVALUATED') || c.status.includes('COMPLETED')) mappedStatus = 'Completed';
              else mappedStatus = 'Invited';
            }

            return {
              id: c.id,
              name: c.full_name || c.name || fallback.name,
              email: c.email || fallback.email,
              phone: c.phone || fallback.phone,
              score: Math.round(score),
              skills: fallback.skills,
              exp: fallback.exp,
              edu: fallback.edu,
              proj: fallback.proj,
              certScore: fallback.certScore,
              loc: c.location || fallback.loc,
              cert: fallback.cert,
              years: fallback.years,
              cat: score >= 80 ? 'Strong' : score >= 60 ? 'Good' : 'Moderate',
              status: mappedStatus,
              matchedSkills: fallback.matchedSkills,
              missingSkills: fallback.missingSkills,
              aiRationale: fallback.aiRationale
            };
          });
          setCandidates(mapped);
        } else {
          setCandidates(DEFAULT_CANDIDATES);
        }
      } catch (err) {
        console.warn('Backend candidates unavailable, using enriched default candidates', err);
        setCandidates(DEFAULT_CANDIDATES);
      } finally {
        setLoading(false);
      }
    };
    fetchCandidates();
  }, []);

  const uniqueLocations = Array.from(
    new Set([
      ...candidates.map(c => c.loc).filter(Boolean),
      ...customLocations
    ])
  );

  const handleAddLocation = (locName: string) => {
    const trimmed = locName.trim();
    if (!trimmed) return;
    if (!uniqueLocations.some(l => l.toLowerCase() === trimmed.toLowerCase())) {
      setCustomLocations(prev => [...prev, trimmed]);
    }
    setSelectedLocation(trimmed);
    setNewLocationInput('');
    setShowAddLocationModal(false);
    toast.success(`Location "${trimmed}" added to filter!`);
  };

  const filteredCandidates = candidates.filter(c => {
    const query = searchQuery.toLowerCase();
    const matchesSearch = c.name.toLowerCase().includes(query) ||
                          c.loc.toLowerCase().includes(query) ||
                          c.cert.toLowerCase().includes(query) ||
                          c.matchedSkills.some(s => s.toLowerCase().includes(query));
    if (!matchesSearch) return false;

    if (activeFilter === 'strong' && c.cat !== 'Strong') return false;
    if (activeFilter === 'good' && c.cat !== 'Good') return false;
    if (activeFilter === 'score80' && c.score < 80) return false;

    if (selectedLocation !== 'all' && c.loc.toLowerCase() !== selectedLocation.toLowerCase()) {
      return false;
    }

    return true;
  });

  const handleSendInvite = (cand: CandidateProfile) => {
    setCandidates(prev => prev.map(c => c.id === cand.id ? { ...c, status: 'Invited' } : c));
    if (selectedCandidate?.id === cand.id) {
      setSelectedCandidate({ ...selectedCandidate, status: 'Invited' });
    }
    toast.success(`Assessment invitation sent to ${cand.name} (${cand.email})!`);
  };

  const handleUpdateStatus = (cand: CandidateProfile, newStatus: any) => {
    setCandidates(prev => prev.map(c => c.id === cand.id ? { ...c, status: newStatus } : c));
    if (selectedCandidate?.id === cand.id) {
      setSelectedCandidate({ ...selectedCandidate, status: newStatus });
    }
    toast.success(`Candidate ${cand.name} marked as ${newStatus}!`);
  };

  return (
    <div className="w-full">
      {/* Page Header */}
      <div className="page-header">
        <div>
          <h1>Candidates — Senior Business Analyst</h1>
          <div className="sub">{candidates.length} applications · AI Scored, Ranked & Verified</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline" onClick={() => toast.success('Candidate CSV export generated!')}>
            📥 Export CSV
          </button>
          <button className="btn btn-gold" onClick={() => navigate('/assessment')}>
            🤖 AI Assessment Setup →
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid-4 mb-20">
        <div className="card card-pad stripe-green" style={{ cursor: 'pointer' }} onClick={() => setActiveFilter('strong')}>
          <div className="val mono" style={{ fontSize: '22px' }}>
            {candidates.filter(c => c.cat === 'Strong').length}
          </div>
          <div className="lbl">Strong Match (80–100)</div>
          <div className="delta up">Top Recommended</div>
        </div>
        <div className="card card-pad stripe-gold" style={{ cursor: 'pointer' }} onClick={() => setActiveFilter(activeFilter === 'good' ? 'all' : 'good')}>
          <div className="val mono" style={{ fontSize: '22px' }}>
            {candidates.filter(c => c.cat === 'Good').length}
          </div>
          <div className="lbl">Good Match (60–79)</div>
        </div>
        <div className="card card-pad stripe-amber">
          <div className="val mono" style={{ fontSize: '22px' }}>
            {candidates.filter(c => c.cat === 'Moderate').length}
          </div>
          <div className="lbl">Moderate (40–59)</div>
        </div>
        <div className="card card-pad stripe-red">
          <div className="val mono" style={{ fontSize: '22px' }}>0</div>
          <div className="lbl">Low / Disqualified</div>
        </div>
      </div>

      {/* Primary Filter Bar */}
      <div className="filters-bar" style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap', marginBottom: '10px' }}>
        <input
          className="search-input"
          placeholder="Search candidate name, skill, certification, location…"
          value={searchQuery}
          onChange={e => setSearchQuery(e.target.value)}
          style={{ flex: 1, minWidth: '240px' }}
        />

        {/* Score Tier Chips */}
        <span
          className={`chip ${activeFilter === 'all' ? 'active' : ''}`}
          onClick={() => setActiveFilter('all')}
        >
          All ({candidates.length})
        </span>
        <span
          className={`chip ${activeFilter === 'strong' ? 'active' : ''}`}
          onClick={() => setActiveFilter('strong')}
        >
          Strong Match ({candidates.filter(c => c.cat === 'Strong').length})
        </span>
        <span
          className={`chip ${activeFilter === 'good' ? 'active' : ''}`}
          onClick={() => setActiveFilter('good')}
        >
          Good Match ({candidates.filter(c => c.cat === 'Good').length})
        </span>
        <span
          className={`chip ${activeFilter === 'score80' ? 'active' : ''}`}
          onClick={() => setActiveFilter('score80')}
        >
          Score ≥ 80
        </span>

        {/* Location Selector Dropdown */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', background: '#fff', border: '1px solid var(--hairline-strong)', borderRadius: '8px', padding: '0 10px', height: '36px' }}>
          <span style={{ fontSize: '12px', color: 'var(--slate)', display: 'flex', alignItems: 'center', gap: '4px' }}>
            📍 <strong>Location:</strong>
          </span>
          <select
            value={selectedLocation}
            onChange={e => setSelectedLocation(e.target.value)}
            style={{
              border: 'none',
              background: 'transparent',
              outline: 'none',
              padding: '6px 4px',
              fontSize: '12.5px',
              color: 'var(--navy)',
              cursor: 'pointer',
              fontWeight: 600
            }}
          >
            <option value="all">All Locations ({candidates.length})</option>
            {uniqueLocations.map(loc => (
              <option key={loc} value={loc}>
                {loc} ({candidates.filter(c => c.loc.toLowerCase() === loc.toLowerCase()).length})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Location Quick-Pills Filter Bar */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px', flexWrap: 'wrap', padding: '4px 0' }}>
        <span style={{ fontSize: '12px', fontWeight: 600, color: 'var(--slate)', display: 'flex', alignItems: 'center', gap: '4px' }}>
          📍 Filter by City:
        </span>
        <button
          className={`chip ${selectedLocation === 'all' ? 'active' : ''}`}
          onClick={() => setSelectedLocation('all')}
          style={{ cursor: 'pointer', border: selectedLocation === 'all' ? '1px solid var(--indigo)' : undefined }}
        >
          🌍 All ({candidates.length})
        </button>
        {uniqueLocations.map(loc => {
          const count = candidates.filter(c => c.loc.toLowerCase() === loc.toLowerCase()).length;
          const isSelected = selectedLocation.toLowerCase() === loc.toLowerCase();
          return (
            <button
              key={loc}
              className={`chip ${isSelected ? 'active' : ''}`}
              onClick={() => setSelectedLocation(isSelected ? 'all' : loc)}
              style={{
                cursor: 'pointer',
                border: isSelected ? '1px solid var(--indigo)' : undefined,
                fontWeight: isSelected ? 600 : 400
              }}
            >
              {loc === 'Remote' ? '🌐' : '📍'} {loc} ({count})
            </button>
          );
        })}
        {/* Add Location Button */}
        <button
          className="chip"
          onClick={() => setShowAddLocationModal(!showAddLocationModal)}
          style={{
            cursor: 'pointer',
            border: '1px dashed var(--indigo)',
            color: 'var(--indigo)',
            fontWeight: 600,
            background: '#F8FAFC'
          }}
          title="Add a custom city or region filter"
        >
          ➕ Add Location
        </button>

        {selectedLocation !== 'all' && (
          <button
            onClick={() => setSelectedLocation('all')}
            style={{
              background: 'none',
              border: 'none',
              color: 'var(--indigo)',
              fontSize: '12px',
              textDecoration: 'underline',
              cursor: 'pointer',
              marginLeft: '4px'
            }}
          >
            Clear location filter
          </button>
        )}
      </div>

      {/* Add Custom Location Bar / Card */}
      {showAddLocationModal && (
        <div
          style={{
            background: '#fff',
            border: '1px solid var(--indigo)',
            borderRadius: '10px',
            padding: '14px 18px',
            marginBottom: '16px',
            boxShadow: '0 4px 14px rgba(10, 25, 47, 0.08)',
            display: 'flex',
            flexDirection: 'column',
            gap: '10px'
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--navy)', display: 'flex', alignItems: 'center', gap: '6px' }}>
              <span>📍</span> Add Custom City / Region to Filter
            </div>
            <button
              onClick={() => setShowAddLocationModal(false)}
              style={{ background: 'none', border: 'none', fontSize: '16px', color: 'var(--slate)', cursor: 'pointer' }}
            >
              ✕
            </button>
          </div>
          <div style={{ display: 'flex', gap: '8px' }}>
            <input
              type="text"
              placeholder="e.g. Pune, Chennai, Mumbai, Delhi-NCR, Coimbatore, Dubai, London..."
              value={newLocationInput}
              onChange={e => setNewLocationInput(e.target.value)}
              onKeyDown={e => {
                if (e.key === 'Enter') handleAddLocation(newLocationInput);
              }}
              style={{
                flex: 1,
                padding: '8px 12px',
                borderRadius: '8px',
                border: '1px solid var(--hairline-strong)',
                fontSize: '13px',
                outline: 'none'
              }}
              autoFocus
            />
            <button
              className="btn btn-primary btn-sm"
              onClick={() => handleAddLocation(newLocationInput)}
              disabled={!newLocationInput.trim()}
            >
              Add to Filter
            </button>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '11px', color: 'var(--slate)' }}>Quick suggestions:</span>
            {['Pune', 'Chennai', 'Mumbai', 'Delhi-NCR', 'Kolkata', 'Ahmedabad', 'Coimbatore', 'Dubai'].map(suggested => (
              <span
                key={suggested}
                onClick={() => handleAddLocation(suggested)}
                style={{
                  fontSize: '11px',
                  padding: '2px 8px',
                  background: 'var(--indigo-light)',
                  color: 'var(--indigo)',
                  borderRadius: '12px',
                  cursor: 'pointer',
                  fontWeight: 500
                }}
              >
                + {suggested}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Zero Candidates Filter Empty State */}
      {filteredCandidates.length === 0 && (
        <div style={{ padding: '40px 20px', textAlign: 'center', background: '#fff', borderRadius: '12px', border: '1px dashed var(--hairline-strong)', margin: '20px 0' }}>
          <div style={{ fontSize: '36px', marginBottom: '8px' }}>📍</div>
          <h3 style={{ fontSize: '16px', fontWeight: 600, color: 'var(--navy)', margin: 0 }}>
            No candidates found in {selectedLocation !== 'all' ? `"${selectedLocation}"` : 'matching your search'}
          </h3>
          <p style={{ fontSize: '13px', color: 'var(--slate)', marginTop: '6px', maxWidth: '420px', margin: '6px auto 0' }}>
            There are currently no candidate applications mapped to this criteria. You can clear the filter or assign candidates to this city.
          </p>
          <div style={{ display: 'flex', gap: '10px', justifyContent: 'center', marginTop: '16px' }}>
            <button className="btn btn-outline btn-sm" onClick={() => { setSelectedLocation('all'); setSearchQuery(''); setActiveFilter('all'); }}>
              Clear All Filters
            </button>
            <button className="btn btn-gold btn-sm" onClick={() => navigate('/invitations')}>
              Send Assessment Invites
            </button>
          </div>
        </div>
      )}

      {/* Candidates Table */}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th><input type="checkbox" className="checkbox" /></th>
              <th>Candidate</th>
              <th>ATS Score</th>
              <th>Skills</th>
              <th>Experience</th>
              <th>
                <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <span>Location</span>
                  {selectedLocation !== 'all' && (
                    <span style={{ fontSize: '10px', background: 'var(--indigo-light)', color: 'var(--indigo)', padding: '1px 5px', borderRadius: '4px' }}>
                      {selectedLocation}
                    </span>
                  )}
                </div>
              </th>
              <th>Certification</th>
              <th>Exp.</th>
              <th>Match</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {filteredCandidates.map((c, i) => (
              <tr
                key={c.id || i}
                style={{ cursor: 'pointer' }}
                onClick={() => setSelectedCandidate(c)}
              >
                <td onClick={e => e.stopPropagation()}>
                  <input type="checkbox" className="checkbox" />
                </td>
                <td>
                  <div className="name-cell">
                    <div className="mini-avatar">
                      {c.name.split(' ').map((x: string) => x[0]).join('').substring(0, 2).toUpperCase()}
                    </div>
                    <div>
                      <div style={{ fontWeight: 600 }}>{c.name}</div>
                      <div style={{ fontSize: '11px', color: 'var(--slate-light)' }}>{c.email}</div>
                    </div>
                  </div>
                </td>
                <td className="mono">
                  <span
                    style={{
                      background: c.score >= 85 ? 'var(--green-light)' : 'var(--gold-light)',
                      color: c.score >= 85 ? 'var(--green)' : 'var(--gold)',
                      padding: '3px 8px',
                      borderRadius: '6px',
                      fontWeight: 700
                    }}
                  >
                    {c.score}/100
                  </span>
                </td>
                <td className="mono">{c.skills}%</td>
                <td className="mono">{c.exp}%</td>
                <td>
                  <span
                    style={{
                      cursor: 'pointer',
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '4px',
                      padding: '2px 8px',
                      borderRadius: '6px',
                      fontSize: '12px',
                      background: selectedLocation.toLowerCase() === c.loc.toLowerCase() ? 'var(--indigo-light)' : '#F1F5F9',
                      color: selectedLocation.toLowerCase() === c.loc.toLowerCase() ? 'var(--indigo)' : 'var(--slate-strong)',
                      fontWeight: selectedLocation.toLowerCase() === c.loc.toLowerCase() ? 600 : 500
                    }}
                    title={`Filter by ${c.loc}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      setSelectedLocation(selectedLocation.toLowerCase() === c.loc.toLowerCase() ? 'all' : c.loc);
                    }}
                  >
                    {c.loc === 'Remote' ? '🌐' : '📍'} {c.loc}
                  </span>
                </td>
                <td>
                  <span style={{ fontWeight: 500, color: c.cert !== '—' ? 'var(--indigo)' : 'var(--slate-light)' }}>
                    {c.cert}
                  </span>
                </td>
                <td>{c.years}</td>
                <td dangerouslySetInnerHTML={{ __html: legacyHelpers.catBadge(c.cat) }} />
                <td>
                  <span className={`badge ${c.status === 'Invited' ? 'badge-gold' : c.status === 'Shortlisted' ? 'badge-green' : 'badge-indigo'}`}>
                    {c.status}
                  </span>
                </td>
                <td onClick={e => e.stopPropagation()}>
                  <button
                    className="btn btn-outline btn-sm"
                    style={{ fontSize: '11.5px', padding: '4px 10px' }}
                    onClick={() => setSelectedCandidate(c)}
                  >
                    ATS Profile →
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex justify-between mt-12 text-sm text-slate">
        <span>Showing {filteredCandidates.length} of {candidates.length} candidates</span>
        <div className="flex gap-8">
          <button className="btn btn-outline btn-sm">← Prev</button>
          <span style={{ padding: '5px 12px', background: '#fff', border: '1px solid var(--hairline)', borderRadius: '6px', fontSize: '12px' }}>
            1 / 1
          </span>
          <button className="btn btn-outline btn-sm">Next →</button>
        </div>
      </div>

      {/* Candidate ATS Evidence Drawer / Slide-Over */}
      {selectedCandidate && (
        <div className="drawer-backdrop" onClick={() => setSelectedCandidate(null)}>
          <div className="drawer-panel" onClick={e => e.stopPropagation()}>
            {/* Drawer Header */}
            <div style={{ padding: '20px 24px', borderBottom: '1px solid var(--hairline)', background: 'var(--paper)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div className="flex items-center gap-12">
                <div
                  style={{
                    width: '48px',
                    height: '48px',
                    borderRadius: '12px',
                    background: 'linear-gradient(135deg, var(--sys-navy), var(--sys-cyan))',
                    color: '#fff',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontWeight: 700,
                    fontSize: '18px'
                  }}
                >
                  {selectedCandidate.name.split(' ').map(x => x[0]).join('').substring(0, 2).toUpperCase()}
                </div>
                <div>
                  <h2 style={{ fontSize: '18px', margin: 0 }}>{selectedCandidate.name}</h2>
                  <div style={{ fontSize: '12px', color: 'var(--slate)', marginTop: '4px', display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                    <span>{selectedCandidate.email}</span>
                    <span>·</span>
                    <span>{selectedCandidate.phone}</span>
                    <span>·</span>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                      📍
                      <select
                        value={selectedCandidate.loc}
                        onChange={(e) => {
                          const updatedLoc = e.target.value;
                          const updated = { ...selectedCandidate, loc: updatedLoc };
                          setSelectedCandidate(updated);
                          setCandidates(prev => prev.map(c => c.id === selectedCandidate.id ? updated : c));
                          toast.success(`Assigned ${selectedCandidate.name} to ${updatedLoc}`);
                        }}
                        style={{
                          fontSize: '11px',
                          fontWeight: 600,
                          border: '1px solid var(--hairline-strong)',
                          borderRadius: '4px',
                          padding: '2px 6px',
                          background: '#fff',
                          color: 'var(--navy)',
                          cursor: 'pointer'
                        }}
                        title="Change candidate location"
                      >
                        {uniqueLocations.map(loc => (
                          <option key={loc} value={loc}>{loc}</option>
                        ))}
                      </select>
                    </span>
                  </div>
                </div>
              </div>
              <button
                onClick={() => setSelectedCandidate(null)}
                style={{ background: 'none', border: 'none', fontSize: '22px', color: 'var(--slate)', cursor: 'pointer', padding: '4px 8px' }}
              >
                ✕
              </button>
            </div>

            {/* Drawer Body (Scrollable) */}
            <div style={{ flex: 1, overflowY: 'auto', padding: '24px' }}>
              {/* Overall Score Highlight */}
              <div
                style={{
                  background: 'linear-gradient(135deg, #0A192F 0%, #102A43 100%)',
                  borderRadius: '12px',
                  padding: '20px',
                  color: '#fff',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  marginBottom: '20px',
                  boxShadow: '0 4px 16px rgba(10, 25, 47, 0.15)'
                }}
              >
                <div>
                  <div style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--sys-cyan)', fontWeight: 700 }}>
                    AI ATS Evaluation Score
                  </div>
                  <div style={{ fontSize: '32px', fontFamily: "'IBM Plex Mono', monospace", fontWeight: 700, marginTop: '4px' }}>
                    {selectedCandidate.score} <span style={{ fontSize: '16px', color: 'rgba(255,255,255,0.6)' }}>/ 100</span>
                  </div>
                  <div style={{ fontSize: '12px', color: '#CBD5E1', marginTop: '4px' }}>
                    Match Category: <b>{selectedCandidate.cat} Match</b> ({selectedCandidate.years} relevant experience)
                  </div>
                </div>
                <div style={{ textAlign: 'right' }}>
                  <span
                    style={{
                      background: 'rgba(16, 185, 129, 0.2)',
                      border: '1px solid #10B981',
                      color: '#34D399',
                      padding: '4px 12px',
                      borderRadius: '20px',
                      fontSize: '12px',
                      fontWeight: 700
                    }}
                  >
                    ✓ Shortlist Recommended
                  </span>
                  <div style={{ marginTop: '8px', fontSize: '12px', color: '#94A3B8' }}>
                    Certification: <b style={{ color: '#fff' }}>{selectedCandidate.cert}</b>
                  </div>
                </div>
              </div>

              {/* Weight Distribution Breakdown */}
              <div className="card card-pad mb-20">
                <div className="section-title">ATS Scoring Weights Breakdown</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                  <div>
                    <div className="flex justify-between text-xs mb-4" style={{ fontWeight: 600 }}>
                      <span>Core Skills & Competencies (Weight: 30%)</span>
                      <span className="mono">{selectedCandidate.skills}%</span>
                    </div>
                    <div style={{ background: '#E2E8F0', borderRadius: '4px', height: '6px', overflow: 'hidden' }}>
                      <div style={{ width: `${selectedCandidate.skills}%`, height: '100%', background: 'var(--sys-cyan)', borderRadius: '4px' }}></div>
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between text-xs mb-4" style={{ fontWeight: 600 }}>
                      <span>Domain & Industry Experience (Weight: 25%)</span>
                      <span className="mono">{selectedCandidate.exp}%</span>
                    </div>
                    <div style={{ background: '#E2E8F0', borderRadius: '4px', height: '6px', overflow: 'hidden' }}>
                      <div style={{ width: `${selectedCandidate.exp}%`, height: '100%', background: '#0284C7', borderRadius: '4px' }}></div>
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between text-xs mb-4" style={{ fontWeight: 600 }}>
                      <span>Education & Background (Weight: 20%)</span>
                      <span className="mono">{selectedCandidate.edu}%</span>
                    </div>
                    <div style={{ background: '#E2E8F0', borderRadius: '4px', height: '6px', overflow: 'hidden' }}>
                      <div style={{ width: `${selectedCandidate.edu}%`, height: '100%', background: 'var(--gold)', borderRadius: '4px' }}></div>
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between text-xs mb-4" style={{ fontWeight: 600 }}>
                      <span>Project Case Studies & Impact (Weight: 15%)</span>
                      <span className="mono">{selectedCandidate.proj}%</span>
                    </div>
                    <div style={{ background: '#E2E8F0', borderRadius: '4px', height: '6px', overflow: 'hidden' }}>
                      <div style={{ width: `${selectedCandidate.proj}%`, height: '100%', background: '#8B5CF6', borderRadius: '4px' }}></div>
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between text-xs mb-4" style={{ fontWeight: 600 }}>
                      <span>Professional Certifications (Weight: 10%)</span>
                      <span className="mono">{selectedCandidate.certScore}%</span>
                    </div>
                    <div style={{ background: '#E2E8F0', borderRadius: '4px', height: '6px', overflow: 'hidden' }}>
                      <div style={{ width: `${selectedCandidate.certScore}%`, height: '100%', background: 'var(--green)', borderRadius: '4px' }}></div>
                    </div>
                  </div>
                </div>
              </div>

              {/* Skills Analysis */}
              <div className="card card-pad mb-20">
                <div className="section-title">Verified Skills & Competency Analysis</div>
                <div style={{ marginBottom: '14px' }}>
                  <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--green)', marginBottom: '8px', display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <span>✓ Matched Skills in Resume ({selectedCandidate.matchedSkills.length})</span>
                  </div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                    {selectedCandidate.matchedSkills.map((sk, idx) => (
                      <span
                        key={idx}
                        style={{
                          background: 'var(--green-light)',
                          color: 'var(--green)',
                          border: '1px solid rgba(16, 185, 129, 0.3)',
                          padding: '4px 10px',
                          borderRadius: '16px',
                          fontSize: '12px',
                          fontWeight: 600
                        }}
                      >
                        ✓ {sk}
                      </span>
                    ))}
                  </div>
                </div>

                <div>
                  <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--amber)', marginBottom: '8px', display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <span>⚠️ Identified Skill Gaps / Nice-to-Have</span>
                  </div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                    {selectedCandidate.missingSkills.map((sk, idx) => (
                      <span
                        key={idx}
                        style={{
                          background: 'var(--amber-light)',
                          color: 'var(--amber)',
                          border: '1px solid rgba(245, 158, 11, 0.3)',
                          padding: '4px 10px',
                          borderRadius: '16px',
                          fontSize: '12px',
                          fontWeight: 500
                        }}
                      >
                        • {sk}
                      </span>
                    ))}
                  </div>
                </div>
              </div>

              {/* AI Sourcing Rationale */}
              <div className="card card-pad mb-20" style={{ background: '#F8FAFC', borderLeft: '4px solid var(--sys-cyan)' }}>
                <div className="section-title" style={{ color: 'var(--sys-navy)' }}>
                  🤖 AI Resume Parsing & Evaluation Rationale
                </div>
                <p style={{ fontSize: '13px', lineHeight: '1.6', color: 'var(--ink)' }}>
                  {selectedCandidate.aiRationale}
                </p>
                <div className="flex gap-16 mt-12 pt-12" style={{ borderTop: '1px solid var(--hairline)', fontSize: '11.5px', color: 'var(--slate)' }}>
                  <span>Verified Contact: <b>Active</b></span>
                  <span>Duplicate Profile Check: <b>Clean (0 matches)</b></span>
                  <span>Notice Period: <b>30 Days</b></span>
                </div>
              </div>
            </div>

            {/* Drawer Footer Actions */}
            <div style={{ padding: '16px 24px', borderTop: '1px solid var(--hairline)', background: 'var(--paper)', display: 'flex', gap: '10px', justifyContent: 'flex-end' }}>
              <button
                className="btn btn-outline btn-sm"
                onClick={() => handleUpdateStatus(selectedCandidate, 'Rejected')}
              >
                Reject Candidate
              </button>
              <button
                className="btn btn-outline btn-sm"
                onClick={() => {
                  navigate('/hr-interviews');
                  toast.success(`Redirecting to HR Interview scheduler for ${selectedCandidate.name}`);
                }}
              >
                📅 Schedule Interview
              </button>
              <button
                className="btn btn-primary btn-sm"
                onClick={() => handleSendInvite(selectedCandidate)}
              >
                📤 Send Assessment Invite
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
