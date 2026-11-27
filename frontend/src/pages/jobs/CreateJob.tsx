import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';
import { legacyHelpers } from '../../lib/legacy-html';

export default function CreateJob() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);

  // Form State
  const [title, setTitle] = useState('Senior Business Analyst');
  const [department, setDepartment] = useState('Analytics & Insights');
  const [location, setLocation] = useState('Hyderabad, India (Hybrid)');
  const [description, setDescription] = useState('We are looking for a Senior Business Analyst to lead requirement gathering, stakeholder workshops, and data-driven decision support across our analytics platform. You will translate business needs into functional specs, partner with engineering and design, and own reporting dashboards end-to-end.');

  const handleSave = async () => {
    setLoading(true);
    try {
      await api.post('/jobs/', {
        title,
        department,
        location,
        employment_type: 'FULL_TIME',
        experience_min: 4,
        experience_max: 7,
        salary_min: 1200000,
        salary_max: 2000000,
        description,
        education: 'B.Tech / MBA preferred',
        skills: [
          { name: 'SQL', importance: 'REQUIRED', weight: 1.0 },
          { name: 'Power BI', importance: 'REQUIRED', weight: 1.0 },
          { name: 'Stakeholder Mgmt', importance: 'REQUIRED', weight: 1.0 },
          { name: 'Python', importance: 'PREFERRED', weight: 0.5 }
        ]
      });
      // In a real app we might pass the newly created Job ID here
      navigate('/ats-config');
    } catch (err) {
      console.error("Failed to create job", err);
      // Fallback for visual fidelity continuation
      navigate('/ats-config');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Create Job Opening</h1>
          <div className="sub">Define the role — this feeds AI screening, ATS scoring & question generation</div>
        </div>
        <div className="flex gap-8">
          <button className="btn btn-outline" disabled={loading}>Save Draft</button>
          <button className="btn btn-primary" onClick={handleSave} disabled={loading}>
            {loading ? 'Saving...' : 'Continue → Configure ATS'}
          </button>
        </div>
      </div>

      <div className="stepper">
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepEl(1, 'Job Details', 'active') }} style={{display: 'inline-block'}} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepLine() }} style={{display: 'inline-block', width: '60px', verticalAlign: 'middle'}} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepEl(2, 'ATS Configuration', '') }} style={{display: 'inline-block'}} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepLine() }} style={{display: 'inline-block', width: '60px', verticalAlign: 'middle'}} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepEl(3, 'Run Screening', '') }} style={{display: 'inline-block'}} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepLine() }} style={{display: 'inline-block', width: '60px', verticalAlign: 'middle'}} />
        <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepEl(4, 'Assessment', '') }} style={{display: 'inline-block'}} />
      </div>

      <div className="grid-2">
        <div className="card card-pad">
          <div className="section-title">Job Details</div>
          <div className="form-grid">
            <div className="field">
              <label>Job Title *</label>
              <input value={title} onChange={e => setTitle(e.target.value)} placeholder="e.g. Senior Business Analyst"/>
            </div>
            <div className="field">
              <label>Department *</label>
              <select value={department} onChange={e => setDepartment(e.target.value)}>
                <option>Analytics & Insights</option>
                <option>Product</option>
                <option>Engineering</option>
                <option>HR</option>
              </select>
            </div>
            <div className="field">
              <label>Location *</label>
              <input value={location} onChange={e => setLocation(e.target.value)} />
            </div>
            <div className="field">
              <label>Employment Type</label>
              <select><option>Full-time</option><option>Part-time</option><option>Contract</option><option>Internship</option></select>
            </div>
            <div className="field"><label>Experience Range</label><input defaultValue="4 – 7 years"/></div>
            <div className="field"><label>Education</label><input defaultValue="B.Tech / MBA preferred"/></div>
            <div className="field"><label>Salary Range (LPA)</label><input defaultValue="12 – 20 LPA"/></div>
            <div className="field"><label>Application Deadline</label><input type="date"/></div>
          </div>
          <div className="field">
            <label>Job Description *</label>
            <textarea value={description} onChange={e => setDescription(e.target.value)} rows={6}></textarea>
          </div>
          <div className="form-grid">
            <div className="field"><label>Required Skills</label>
              <div className="tag-input" dangerouslySetInnerHTML={{ __html:
                ['SQL','Power BI','Stakeholder Mgmt','Agile/JIRA','Requirement Gathering'].map(t => legacyHelpers.tag(t)).join('') +
                '<input style="border:none;outline:none;font-size:12px;flex:1;min-width:80px;" placeholder="Add skill…"/>'
              }} />
            </div>
            <div className="field"><label>Preferred Skills</label>
              <div className="tag-input" dangerouslySetInnerHTML={{ __html:
                ['Python','Tableau','A/B Testing'].map(t => legacyHelpers.tag(t)).join('') +
                '<input style="border:none;outline:none;font-size:12px;flex:1;min-width:80px;" placeholder="Add skill…"/>'
              }} />
            </div>
          </div>
        </div>

        <div>
          <div className="card card-pad mb-16" style={{height: 'fit-content'}}>
            <div className="section-title">Live Preview</div>
            <h3 style={{fontSize: '17px'}}>{title}</h3>
            <div className="text-sm text-slate mt-6">{location} · Full-time · 4–7 yrs · 12–20 LPA</div>
            <div className="divider"></div>
            <div className="text-xs text-slate mb-8 font-bold" style={{textTransform: 'uppercase', letterSpacing: '.04em'}}>Description</div>
            <div className="text-sm" style={{lineHeight: 1.5, color: 'var(--ink)'}}>
              {description}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
