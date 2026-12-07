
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
  const [identityConsent, setIdentityConsent] = useState(false);

  const [resume, setResume] = useState<File | null>(null);
  const [photo, setPhoto] = useState<File | null>(null);

  const selectedJob = jobs.find(
    (job) => String(job.id) === selectedJobId
  );

  useEffect(() => {
    const fetchJobs = async () => {
      setJobsLoading(true);
      setJobsError('');

      try {
        const res = await api.get('/jobs/public');

        const availableJobs: JobOption[] = Array.isArray(res.data)
          ? res.data
          : res.data?.jobs || res.data?.items || [];

        setJobs(availableJobs);

        setSelectedJobId((current) => {
          if (
            current &&
            (availableJobs.length === 0 ||
              availableJobs.some(
                (job) => String(job.id) === String(current)
              ))
          ) {
            return String(current);
          }

          return String(availableJobs[0]?.id || '');
        });
      } catch (err) {
        console.warn('Could not fetch jobs list:', err);
        setJobsError(
          'Job openings could not be loaded. Please try again later.'
        );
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

    if (!firstName.trim() || !lastName.trim()) {
      toast.error('Please enter your first and last name.');
      return;
    }

    if (!email.trim() || !phone.trim() || !location.trim()) {
      toast.error('Please complete all required personal details.');
      return;
    }

    if (!resume) {
      toast.error('Please upload your resume (PDF or DOCX).');
      return;
    }

    if (!photo) {
      toast.error(
        'Please upload the reference photo required for the assessment identity check.'
      );
      return;
    }

    if (!identityConsent) {
      toast.error(
        'Please confirm the identity-verification consent before submitting.'
      );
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
      formData.append('first_name', firstName.trim());
      formData.append('last_name', lastName.trim());
      formData.append('email', email.trim());
      formData.append('phone', phone.trim());
      formData.append('location', location.trim());
      formData.append('experience', experience.trim());

      formData.append('resume', resume);
      formData.append('photo', photo);

      formData.append(
        'identity_verification_consent',
        String(identityConsent)
      );

      const response = await api.post(
        '/resume-intake/public/single',
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
        }
      );

      console.log('Application response:', response.data);

      toast.success('Application submitted successfully!');
      navigate('/candidate-view/invitation');
    } catch (err: any) {
      console.error('Application submit error:', err);

      toast.error(
        err?.response?.data?.detail ||
          'Application submission failed. Please check inputs.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="cand-shell">
      <div className="cand-card">
        <div className="cand-logo">
          <span
            style={{
              fontFamily: "'Inter', sans-serif",
              fontSize: '20px',
              fontWeight: 800,
              color: 'var(--sys-navy)',
              letterSpacing: '-0.3px',
            }}
          >
            SYS<span style={{ color: 'var(--sys-cyan)' }}>INTELLI</span> AI
          </span>
        </div>

        <h2
          style={{
            fontSize: '22px',
            textAlign: 'center',
            marginBottom: '6px',
          }}
        >
          Apply for {selectedJob?.title || 'an Open Position'}
        </h2>

        <p
          style={{
            color: 'var(--slate)',
            fontSize: '13px',
            textAlign: 'center',
            marginBottom: '24px',
          }}
        >
          {[selectedJob?.department, selectedJob?.location]
            .filter(Boolean)
            .join(' · ') || 'Select an available job opening below'}
        </p>

        <div className="stepper" style={{ justifyContent: 'center' }}>
          <div
            dangerouslySetInnerHTML={{
              __html: legacyHelpers.stepEl(1, 'Personal Info', 'active'),
            }}
            style={{ display: 'inline-block' }}
          />
          <div
            dangerouslySetInnerHTML={{
              __html: legacyHelpers.stepLine(),
            }}
            style={{
              display: 'inline-block',
              width: '40px',
              verticalAlign: 'middle',
            }}
          />
          <div
            dangerouslySetInnerHTML={{
              __html: legacyHelpers.stepEl(2, 'Upload Documents', ''),
            }}
            style={{ display: 'inline-block' }}
          />
          <div
            dangerouslySetInnerHTML={{
              __html: legacyHelpers.stepLine(),
            }}
            style={{
              display: 'inline-block',
              width: '40px',
              verticalAlign: 'middle',
            }}
          />
          <div
            dangerouslySetInnerHTML={{
              __html: legacyHelpers.stepEl(3, 'Review & Submit', ''),
            }}
            style={{ display: 'inline-block' }}
          />
        </div>

        <form onSubmit={handleSubmit}>
          {jobs.length > 0 && (
            <div
              className="field mt-12"
              style={{ marginBottom: '16px' }}
            >
              <label>Select Job Opening *</label>

              <select
                value={selectedJobId}
                onChange={(e) => setSelectedJobId(e.target.value)}
                style={{
                  width: '100%',
                  padding: '10px 12px',
                  borderRadius: '6px',
                  border: '1px solid var(--hairline-strong)',
                  background: 'var(--paper)',
                }}
              >
                {jobs.map((job) => (
                  <option key={job.id} value={job.id}>
                    {job.title}
                    {job.location ? ` (${job.location})` : ''}
                  </option>
                ))}
              </select>
            </div>
          )}

          {jobsLoading ? (
            <div className="text-sm text-slate mt-12">
              Loading job openings…
            </div>
          ) : jobs.length === 0 ? (
            <div className="alert alert-amber mt-12">
              <span className="alert-icon">⚠️</span>
              <span>
                {jobsError ||
                  'No active job openings are available. Please check the selected job before submitting.'}
              </span>
            </div>
          ) : null}

          <div className="form-grid" style={{ marginTop: '10px' }}>
            <div className="field">
              <label>First Name *</label>
              <input
                placeholder="Ananya"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                required
              />
            </div>

            <div className="field">
              <label>Last Name *</label>
              <input
                placeholder="Reddy"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                required
              />
            </div>

            <div className="field">
              <label>Email Address *</label>
              <input
                type="email"
                placeholder="ananya@email.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="field">
              <label>Phone Number *</label>
              <input
                placeholder="+91 98765 43210"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                required
              />
            </div>

            <div className="field">
              <label>Current Location *</label>
              <input
                placeholder="Hyderabad, India"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                required
              />
            </div>

            <div className="field">
              <label>Total Experience</label>
              <input
                placeholder="5 years"
                value={experience}
                onChange={(e) => setExperience(e.target.value)}
              />
            </div>
          </div>

          <div className="field mt-12">
            <label>
              Resume *{' '}
              <span
                style={{
                  fontWeight: 400,
                  color: 'var(--slate)',
                }}
              >
                (PDF, DOCX — max 10MB)
              </span>
            </label>

            <label
              style={{
                border: '2px dashed var(--hairline-strong)',
                borderRadius: '8px',
                padding: '24px',
                textAlign: 'center',
                background: 'var(--paper)',
                cursor: 'pointer',
                display: 'block',
              }}
            >
              <input
                type="file"
                accept=".pdf,.docx"
                style={{ display: 'none' }}
                onChange={(e) =>
                  setResume(e.target.files?.[0] || null)
                }
              />

              <div style={{ fontSize: '28px', marginBottom: '8px' }}>
                📄
              </div>

              <div style={{ fontSize: '13px', fontWeight: 600 }}>
                {resume
                  ? resume.name
                  : 'Drop resume here or click to browse'}
              </div>

              <div className="text-xs text-slate mt-6">
                AI will automatically parse your resume for ATS scoring
              </div>
            </label>
          </div>

          <div className="field mt-12">
            <label>
              Reference Photo *{' '}
              <span
                style={{
                  fontWeight: 400,
                  color: 'var(--slate)',
                }}
              >
                (JPG, PNG — face clearly visible)
              </span>
            </label>

            <label
              style={{
                border: '2px dashed var(--amber)',
                borderRadius: '8px',
                padding: '20px',
                textAlign: 'center',
                background: 'var(--amber-light)',
                cursor: 'pointer',
                display: 'block',
              }}
            >
              <input
                type="file"
                accept="image/jpeg,image/png"
                style={{ display: 'none' }}
                onChange={(e) =>
                  setPhoto(e.target.files?.[0] || null)
                }
              />

              <div style={{ fontSize: '28px', marginBottom: '8px' }}>
                📷
              </div>

              <div
                style={{
                  fontSize: '13px',
                  fontWeight: 600,
                  color: 'var(--amber)',
                }}
              >
                {photo
                  ? photo.name
                  : 'Required: Upload Your Photograph'}
              </div>

              <div className="text-xs text-slate mt-6">
                Used for face verification during the proctored assessment.
                Must match your live webcam.
              </div>
            </label>
          </div>

          <div className="field mt-12">
            <label
              style={{
                display: 'flex',
                alignItems: 'flex-start',
                gap: '10px',
                fontWeight: 500,
              }}
            >
              <input
                type="checkbox"
                checked={identityConsent}
                onChange={(event) =>
                  setIdentityConsent(event.target.checked)
                }
                required
                style={{ marginTop: '3px' }}
              />

              <span>
                I consent to use of this reference photo for identity
                verification during the assessment for this application.
              </span>
            </label>
          </div>

          <div className="alert alert-amber mt-12">
            <span className="alert-icon">ℹ️</span>
            <span>
              Before production use, the organization must provide an
              approved privacy notice, retention policy and consent-recording
              process. The submission sends an identity-verification consent
              field; the API must persist that consent.
            </span>
          </div>

          <button
            type="submit"
            disabled={
              loading ||
              jobsLoading ||
              !selectedJobId ||
              !identityConsent
            }
            className="btn btn-primary w-full mt-16"
            style={{
              justifyContent: 'center',
              padding: '12px',
              opacity:
                loading || jobsLoading || !selectedJobId || !identityConsent
                  ? 0.6
                  : 1,
              cursor:
                loading || jobsLoading || !selectedJobId || !identityConsent
                  ? 'not-allowed'
                  : 'pointer',
            }}
          >
            {loading ? 'Submitting...' : 'Submit Application →'}
          </button>
        </form>
      </div>
    </div>
  );
}
