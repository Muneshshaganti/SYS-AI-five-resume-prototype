import React, { useState, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../../lib/api';
import { legacyHelpers } from '../../lib/legacy-html';
import { toast } from 'react-hot-toast';

interface JobOption {
  id: string;
  title: string;
  department?: string;
  location?: string;
}

export default function Apply() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const queryJobId = searchParams.get('job_id') || '';

  const [jobs, setJobs] = useState<JobOption[]>([]);
  const [selectedJobId, setSelectedJobId] = useState(queryJobId);
  const [loading, setLoading] = useState(false);

  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [location, setLocation] = useState('Hyderabad, India');
  const [experience, setExperience] = useState('3 years');

  const [resume, setResume] = useState<File | null>(null);
  const [photo, setPhoto] = useState<File | null>(null);

  useEffect(() => {
    const fetchJobs = async () => {
      try {
        const res = await api.get('/jobs');
        if (res.data && res.data.length > 0) {
          setJobs(res.data);
          setSelectedJobId(current => current || res.data[0].id);
        }
      } catch (err) {
        console.warn("Could not fetch jobs list:", err);
      }
    };
    fetchJobs();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedJobId) {
      toast.error('Please select an active job opening.');
      return;
    }
    if (!resume) {
      toast.error('Please upload your resume (PDF or DOCX).');
      return;
    }
    if (!photo) {
      toast.error('Please upload the reference photo required for the assessment identity check.');
      return;
    }
    if (resume.size > 10 * 1024 * 1024) {
      toast.error('Resume must be 10MB or smaller.');
      return;
    }
    if (photo.size > 5 * 1024 * 1024) {
      toast.error('Reference photo must be 5MB or smaller.');
      return;
    }

    setLoading(true);
    try {
      const formData = new FormData();
      formData.append('job_id', selectedJobId || '00000000-0000-0000-0000-000000000000');
      formData.append('full_name', `${firstName.trim()} ${lastName.trim()}`);
      formData.append('email', email.trim());
      formData.append('phone', phone.trim());
      formData.append('location', location.trim());
      formData.append('experience', experience.trim());
      formData.append('resume', resume);
      formData.append('photo', photo);

      await api.post('/candidates/applications/submit', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      toast.success('Application submitted successfully!');
      navigate('/candidate-view/invitation');
    } catch (err: any) {
      console.error("Application submit error:", err);
      toast.error(err?.response?.data?.detail || 'Application submission failed. Please check inputs.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="cand-shell">
      <div className="cand-card">
        <div className="cand-logo">
          <span style={{fontFamily: "'Inter', sans-serif", fontSize: '20px', fontWeight: 800, color: 'var(--sys-navy)', letterSpacing: '-0.3px'}}>
            SYS<span style={{color: 'var(--sys-cyan)'}}>INTELLI</span> AI
          </span>
        </div>
        <h2 style={{fontSize: '22px', textAlign: 'center', marginBottom: '6px'}}>Apply for Senior Business Analyst</h2>
        <p style={{color: 'var(--slate)', fontSize: '13px', textAlign: 'center', marginBottom: '24px'}}>Hyderabad, India · Full-time · 4–7 yrs</p>

        <div className="stepper" style={{justifyContent: 'center'}}>
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepEl(1, 'Personal Info', 'active') }} style={{display: 'inline-block'}} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepLine() }} style={{display: 'inline-block', width: '40px', verticalAlign: 'middle'}} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepEl(2, 'Upload Documents', '') }} style={{display: 'inline-block'}} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepLine() }} style={{display: 'inline-block', width: '40px', verticalAlign: 'middle'}} />
          <div dangerouslySetInnerHTML={{ __html: legacyHelpers.stepEl(3, 'Review & Submit', '') }} style={{display: 'inline-block'}} />
        </div>

        <form onSubmit={handleSubmit}>
          {jobs.length > 0 && (
            <div className="field mt-12" style={{marginBottom: '16px'}}>
              <label>Select Job Opening *</label>
              <select
                value={selectedJobId}
                onChange={e => setSelectedJobId(e.target.value)}
                style={{width: '100%', padding: '10px 12px', borderRadius: '6px', border: '1px solid var(--hairline-strong)', background: 'var(--paper)'}}
              >
                {jobs.map(j => (
                  <option key={j.id} value={j.id}>
                    {j.title} {j.location ? `(${j.location})` : ''}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="form-grid" style={{marginTop: '10px'}}>
            <div className="field">
              <label>First Name *</label>
              <input placeholder="Ananya" value={firstName} onChange={e => setFirstName(e.target.value)} required />
            </div>
            <div className="field">
              <label>Last Name *</label>
              <input placeholder="Reddy" value={lastName} onChange={e => setLastName(e.target.value)} required />
            </div>
            <div className="field">
              <label>Email Address *</label>
              <input type="email" placeholder="ananya@email.com" value={email} onChange={e => setEmail(e.target.value)} required />
            </div>
            <div className="field">
              <label>Phone Number *</label>
              <input placeholder="+91 98765 43210" value={phone} onChange={e => setPhone(e.target.value)} required />
            </div>
            <div className="field">
              <label>Current Location *</label>
              <input placeholder="Hyderabad, India" value={location} onChange={e => setLocation(e.target.value)} required />
            </div>
            <div className="field">
              <label>Total Experience</label>
              <input placeholder="5 years" value={experience} onChange={e => setExperience(e.target.value)} />
            </div>
          </div>

          <div className="field mt-12">
            <label>Resume * <span style={{fontWeight: 400, color: 'var(--slate)'}}>(PDF, DOCX — max 10MB)</span></label>
            <label style={{border: '2px dashed var(--hairline-strong)', borderRadius: '8px', padding: '24px', textAlign: 'center', background: 'var(--paper)', cursor: 'pointer', display: 'block'}}>
              <input type="file" accept=".pdf,.docx" style={{display: 'none'}} onChange={e => setResume(e.target.files?.[0] || null)} />
              <div style={{fontSize: '28px', marginBottom: '8px'}}>📄</div>
              <div style={{fontSize: '13px', fontWeight: 600}}>
                {resume ? resume.name : 'Drop resume here or click to browse'}
              </div>
              <div className="text-xs text-slate mt-6">AI will automatically parse your resume for ATS scoring</div>
            </label>
          </div>

          <div className="field mt-12">
            <label>Reference Photo * <span style={{fontWeight: 400, color: 'var(--slate)'}}>(JPG, PNG — face clearly visible)</span></label>
            <label style={{border: '2px dashed var(--amber)', borderRadius: '8px', padding: '20px', textAlign: 'center', background: 'var(--amber-light)', cursor: 'pointer', display: 'block'}}>
              <input type="file" accept="image/jpeg,image/png" style={{display: 'none'}} onChange={e => setPhoto(e.target.files?.[0] || null)} />
              <div style={{fontSize: '28px', marginBottom: '8px'}}>📷</div>
              <div style={{fontSize: '13px', fontWeight: 600, color: 'var(--amber)'}}>
                {photo ? photo.name : 'Required: Upload Your Photograph'}
              </div>
              <div className="text-xs text-slate mt-6">Used for face verification during the proctored assessment. Must match your live webcam.</div>
            </label>
          </div>

          <div className="alert alert-indigo mt-12">
            <span className="alert-icon">🔒</span>
            <span>By uploading, you consent to biometric face verification during the online assessment. Your data is encrypted and stored securely.</span>
          </div>

          <button type="submit" disabled={loading} className="btn btn-primary w-full mt-16" style={{justifyContent: 'center', padding: '12px'}}>
            {loading ? 'Submitting...' : 'Submit Application →'}
          </button>
        </form>
      </div>
    </div>
  );
}
