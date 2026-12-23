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
  const [jobsLoading, setJobsLoading] = useState(true);
  const [jobsError, setJobsError] = useState('');
  const [loading, setLoading] = useState(false);

  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [location, setLocation] = useState('');
  const [experience, setExperience] = useState('');
  const [willingToRelocate, setWillingToRelocate] = useState('');
  const [preferredLocations, setPreferredLocations] = useState('');
  const [identityConsent, setIdentityConsent] = useState(false);

  const [resume, setResume] = useState<File | null>(null);
  const [photo, setPhoto] = useState<File | null>(null);
  const selectedJob = jobs.find((job) => String(job.id) === selectedJobId);

  useEffect(() => {
    const fetchJobs = async () => {
      setJobsLoading(true);
      setJobsError('');
      try {
        const res = await api.get('/jobs/open');
        const availableJobs = Array.isArray(res.data) ? res.data : res.data?.jobs || res.data?.items || [];
        setJobs(availableJobs);
        setSelectedJobId((current) => availableJobs.some((job: JobOption) => String(job.id) === String(current)) ? String(current) : String(availableJobs[0]?.id || ''));
      } catch (err) {
        console.warn("Could not fetch jobs list:", err);
        setJobsError('Job openings could not be loaded. Please try again later.');
      } finally {
        setJobsLoading(false);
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
      toast.error('Please upload the identity-reference photo required by the application intake API.');
      return;
    }
    if (!identityConsent) {
      toast.error('Please confirm the identity-verification consent before submitting.');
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
      formData.append('job_id', selectedJobId);
      formData.append('full_name', `${firstName.trim()} ${lastName.trim()}`);
      formData.append('email', email.trim());
      formData.append('phone', phone.trim());
      formData.append('location', location.trim());
      formData.append('experience', experience.trim());
      if (willingToRelocate !== '') {
        formData.append('willing_to_relocate', willingToRelocate);
      }
      formData.append('preferred_locations', preferredLocations.trim());
      formData.append('resume', resume);
      formData.append('photo', photo);
      formData.append('identity_verification_consent', 'true');

      const response = await api.post('/candidates/applications/submit', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      const receiptToken = response.data?.receipt_token;
      if (typeof receiptToken !== 'string' || receiptToken.length < 24) {
        throw new Error('The application was accepted but a secure receipt token was not returned. Contact recruitment support with your application ID.');
      }
      sessionStorage.setItem('sysai_application_receipt', receiptToken);
      sessionStorage.setItem('sysai_application_id', String(response.data.application_id));
      toast.success('Application submitted successfully!');
      navigate('/candidate-view/submitted?type=application');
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
        <h2 style={{fontSize: '22px', textAlign: 'center', marginBottom: '6px'}}>Apply for {selectedJob?.title || 'an Open Position'}</h2>
        <p style={{color: 'var(--slate)', fontSize: '13px', textAlign: 'center', marginBottom: '24px'}}>{[selectedJob?.department, selectedJob?.location].filter(Boolean).join(' · ') || 'Select an available job opening below'}</p>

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

          {jobsLoading ? <div className="text-sm text-slate mt-12">Loading job openings…</div> : jobs.length === 0 && <div className="alert alert-amber mt-12"><span className="alert-icon">⚠️</span><span>{jobsError || 'No active job openings are available. You cannot submit an application until a job is published.'}</span></div>}

          <div className="form-grid" style={{marginTop: '10px'}}>
            <div className="field">
              <label>First Name *</label>
              <input placeholder="First name" value={firstName} onChange={e => setFirstName(e.target.value)} required />
            </div>
            <div className="field">
              <label>Last Name *</label>
              <input placeholder="Last name" value={lastName} onChange={e => setLastName(e.target.value)} required />
            </div>
            <div className="field">
              <label>Email Address *</label>
              <input type="email" placeholder="name@example.com" value={email} onChange={e => setEmail(e.target.value)} required />
            </div>
            <div className="field">
              <label>Phone Number *</label>
              <input placeholder="+91 98765 43210" value={phone} onChange={e => setPhone(e.target.value)} required />
            </div>
            <div className="field">
              <label>Current Location *</label>
              <input placeholder="City, State, Country" value={location} onChange={e => setLocation(e.target.value)} required />
            </div>
            <div className="field">
              <label>Total Experience (optional)</label>
              <input placeholder="e.g. 1 year, fresher, or not applicable" value={experience} onChange={e => setExperience(e.target.value)} />
            </div>
            <div className="field">
              <label>Willing to relocate? (optional)</label>
              <select value={willingToRelocate} onChange={e => setWillingToRelocate(e.target.value)}>
                <option value="">Not specified</option>
                <option value="true">Yes</option>
                <option value="false">No</option>
              </select>
            </div>
            <div className="field">
              <label>Preferred work locations (optional)</label>
              <input
                placeholder="e.g. Hyderabad, Bengaluru"
                value={preferredLocations}
                onChange={e => setPreferredLocations(e.target.value)}
              />
              <small className="text-xs text-slate">Share cities you can work from. If you leave relocation preference blank, HR may confirm it later.</small>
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
            <label>Identity Reference Photo * <span style={{fontWeight: 400, color: 'var(--slate)'}}>(JPG or PNG — max 5MB)</span></label>
            <label style={{border: '2px dashed var(--amber)', borderRadius: '8px', padding: '20px', textAlign: 'center', background: 'var(--amber-light)', cursor: 'pointer', display: 'block'}}>
              <input type="file" accept="image/jpeg,image/png" style={{display: 'none'}} onChange={e => setPhoto(e.target.files?.[0] || null)} />
              <div style={{fontSize: '28px', marginBottom: '8px'}}>📷</div>
              <div style={{fontSize: '13px', fontWeight: 600, color: 'var(--amber)'}}>
                {photo ? photo.name : 'Upload your identity-reference photo'}
              </div>
              <div className="text-xs text-slate mt-6">The application API stores this file privately as an identity-reference document. Automated face matching and live webcam verification are not connected in this build.</div>
            </label>
          </div>

          <div className="field mt-12">
            <label style={{display: 'flex', alignItems: 'flex-start', gap: '10px', fontWeight: 500}}>
              <input type="checkbox" checked={identityConsent} onChange={(event) => setIdentityConsent(event.target.checked)} required style={{marginTop: '3px'}} />
              <span>I consent to submitting this photo with my application and storing it as an identity-reference file, subject to the organization’s privacy notice and retention policy.</span>
            </label>
          </div>
          <div className="alert alert-amber mt-12">
            <span className="alert-icon">ℹ️</span>
            <span>The application API records this consent and stores the photo in private object storage. The organization must provide an approved privacy notice and retention policy. Automated face matching is not enabled in this build.</span>
          </div>

          <button type="submit" disabled={loading || jobsLoading || jobs.length === 0 || !identityConsent} className="btn btn-primary w-full mt-16" style={{justifyContent: 'center', padding: '12px'}}>
            {loading ? 'Submitting...' : 'Submit Application →'}
          </button>
        </form>
      </div>
    </div>
  );
}
