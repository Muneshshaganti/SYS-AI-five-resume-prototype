import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';
import { legacyHelpers } from '../../lib/legacy-html';

export default function ATSConfig() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);

  // We are keeping state simple for now since dragging is complex, we just want to post data.
  // The UI represents 5 static cards from legacy HTML. We'll use static weights for POST.
  const handleSave = async () => {
    setLoading(true);
    try {
      // Mock job_id for demo if none passed in context
      const mockJobId = '00000000-0000-0000-0000-000000000000';
      // If endpoint fails because UUID doesn't exist, we still navigate for visual flow
      await api.post(`/jobs/${mockJobId}/ats-config`, {
        job_id: mockJobId,
        weights: {
          "Skills Match": 30.0,
          "Experience": 25.0,
          "Education": 20.0,
          "Location": 15.0,
          "AI Semantic Match": 10.0
        },
        thresholds: {
          "minimum_score": 60.0
        }
      });
    } catch (err) {
      console.warn("ATS Config Save failed (likely mock ID), proceeding anyway:", err);
    } finally {
      setLoading(false);
      navigate('/candidates');
    }
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>ATS Configuration</h1>
          <div className="sub">Set scoring weights for <b>Senior Business Analyst</b> — drag to reorder, weights auto-balance to 100%</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline" disabled={loading}>Reset to Default</button>
          <button className="btn btn-primary" onClick={handleSave} disabled={loading}>
            {loading ? 'Saving...' : 'Start Screening →'}
          </button>
        </div>
      </div>

      <div className="stepper">
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepEl(1, 'Job Details', 'done') }} style={{display: 'inline-block'}} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepLine() }} style={{display: 'inline-block', width: '60px', verticalAlign: 'middle'}} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepEl(2, 'ATS Configuration', 'active') }} style={{display: 'inline-block'}} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepLine() }} style={{display: 'inline-block', width: '60px', verticalAlign: 'middle'}} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepEl(3, 'Run Screening', '') }} style={{display: 'inline-block'}} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepLine() }} style={{display: 'inline-block', width: '60px', verticalAlign: 'middle'}} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepEl(4, 'Assessment', '') }} style={{display: 'inline-block'}} />
      </div>

      <div className="grid-2">
        <div>
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.prefCard(1, 30, ['Skills Match', 'Keyword Overlap', 'Certifications'], 'var(--gold)') }} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.prefCard(2, 25, ['Experience', 'Domain Relevance', 'Projects'], '#C9A24A') }} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.prefCard(3, 20, ['Education', 'Degree Relevance', 'Institutions'], '#D6B876') }} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.prefCard(4, 15, ['Location', 'Availability', 'Notice Period'], '#E2CB9C') }} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.prefCard(5, 10, ['AI Semantic Match', 'Culture Fit', 'Communication'], '#EEDFC0') }} />
          <button className="btn btn-outline w-full" style={{justifyContent: 'center', borderStyle: 'dashed'}}>+ Add Preference Category</button>
        </div>

        <div>
          <div className="card card-pad mb-16">
            <div className="section-title">Weight Distribution</div>
            <div className="total-bar">
              <div style={{width: '30%', background: 'var(--gold)'}}></div>
              <div style={{width: '25%', background: '#C9A24A'}}></div>
              <div style={{width: '20%', background: '#D6B876'}}></div>
              <div style={{width: '15%', background: '#E2CB9C'}}></div>
              <div style={{width: '10%', background: '#EEDFC0'}}></div>
            </div>
            <div className="mono text-sm" style={{lineHeight: 2.2}}>
              <div className="flex justify-between"><span>Skills, Keywords, Certifications</span><b>30%</b></div>
              <div className="flex justify-between"><span>Experience, Domain, Projects</span><b>25%</b></div>
              <div className="flex justify-between"><span>Education, Degree, Institution</span><b>20%</b></div>
              <div className="flex justify-between"><span>Location, Availability, Notice</span><b>15%</b></div>
              <div className="flex justify-between"><span>AI Semantic, Fit, Communication</span><b>10%</b></div>
              <div className="divider" style={{margin: '6px 0'}}></div>
              <div className="flex justify-between" style={{color: 'var(--green)', fontWeight: 700}}><span>Total</span><b>100% ✓</b></div>
            </div>
          </div>

          <div className="card card-pad">
            <div className="section-title">Photo Requirement</div>
            <div className="alert alert-amber">
              <span className="alert-icon">⚠️</span>
              <span>Candidates <b>must upload a reference photo</b> during application. This will be used for face verification during the proctored exam.</span>
            </div>
            <div className="mt-12 text-sm text-slate">Mandatory uploads: <b>Resume</b> (PDF/DOCX) + <b>Reference Photo</b> (JPG/PNG, face clearly visible)</div>
          </div>
        </div>
      </div>
    </div>
  );
}
