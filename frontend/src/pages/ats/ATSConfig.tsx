
import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

const DEFAULT_WEIGHTS = {
  'Skills Match': 30,
  Experience: 25,
  Education: 15,
  Projects: 10,
  'Certificates & Additional Requirements': 10,
  Location: 10,
};

type WeightKey = keyof typeof DEFAULT_WEIGHTS;

type Job = {
  id: string | number;
  title: string;
  role_code?: string;
};

type ATSConfiguration = {
  id: number;
  role: string;
  version_number: number;
  status: string;
  technical_skills: number;
  experience: number;
  education: number;
  projects: number;
  additional_requirements: number;
  location_suitability: number;
  minimum_threshold: number;
};

export default function ATSConfig() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const queryJobId = searchParams.get('jobId');

  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedJobId, setSelectedJobId] = useState(queryJobId || '');
  const [jobsLoading, setJobsLoading] = useState(true);

  const [weights, setWeights] = useState<Record<WeightKey, number>>({
    ...DEFAULT_WEIGHTS,
  });

  const [minimumScore, setMinimumScore] = useState(60);

  const [configId, setConfigId] = useState<number | null>(null);
  const [configStatus, setConfigStatus] = useState<string | null>(null);
  const [configVersion, setConfigVersion] = useState<number | null>(null);

  const [loading, setLoading] = useState(false);
  const [configLoading, setConfigLoading] = useState(false);

  // ============================================================
  // 1. LOAD JOBS
  // ============================================================

  useEffect(() => {
    let active = true;

    const loadJobs = async () => {
      try {
        const response = await api.get('/jobs');

        const rows = Array.isArray(response.data)
          ? response.data
          : response.data?.jobs || response.data?.items || [];

        if (active) {
          setJobs(rows);

          setSelectedJobId((current) =>
            rows.some((job: Job) => String(job.id) === current)
              ? current
              : String(rows[0]?.id || '')
          );
        }
      } catch (error) {
        console.error('Failed to load jobs', error);
        toast.error('Unable to load job openings.');
      } finally {
        if (active) {
          setJobsLoading(false);
        }
      }
    };

    void loadJobs();

    return () => {
      active = false;
    };
  }, []);

  const selectedJob = jobs.find(
    (job) => String(job.id) === selectedJobId
  );

  // ============================================================
  // 2. LOAD SAVED ATS CONFIGURATION WHEN JOB CHANGES
  // ============================================================

  useEffect(() => {
    if (!selectedJob?.role_code) {
      setWeights({ ...DEFAULT_WEIGHTS });
      setMinimumScore(60);
      setConfigId(null);
      setConfigStatus(null);
      setConfigVersion(null);
      return;
    }

    let active = true;

    const loadConfiguration = async () => {
      setConfigLoading(true);

      // Reset to defaults while loading another role.
      setWeights({ ...DEFAULT_WEIGHTS });
      setMinimumScore(60);
      setConfigId(null);
      setConfigStatus(null);
      setConfigVersion(null);

      try {
        const response = await api.get(
          `/ats-configurations/${encodeURIComponent(selectedJob.role_code!)}`
        );

        if (!active) return;

        const config: ATSConfiguration = response.data;

        setWeights({
          'Skills Match': config.technical_skills,
          Experience: config.experience,
          Education: config.education,
          Projects: config.projects,
          'Certificates & Additional Requirements':
            config.additional_requirements,
          Location: config.location_suitability,
        });

        setMinimumScore(config.minimum_threshold);
        setConfigId(config.id);
        setConfigStatus(config.status);
        setConfigVersion(config.version_number);
      } catch (error: any) {
        if (!active) return;

        if (error?.response?.status === 404) {
          // No saved configuration: keep default values.
          setWeights({ ...DEFAULT_WEIGHTS });
          setMinimumScore(60);
          setConfigId(null);
          setConfigStatus(null);
          setConfigVersion(null);
        } else {
          console.error('Failed to load ATS configuration', error);
          toast.error('Unable to load saved ATS configuration.');
        }
      } finally {
        if (active) {
          setConfigLoading(false);
        }
      }
    };

    void loadConfiguration();

    return () => {
      active = false;
    };
  }, [selectedJob?.role_code]);

  // ============================================================
  // 3. WEIGHT VALIDATION
  // ============================================================

  const totalWeight = useMemo(
    () =>
      Object.values(weights).reduce(
        (total, value) => total + Number(value || 0),
        0
      ),
    [weights]
  );

  const isValid =
    Object.values(weights).every(
      (value) =>
        Number.isFinite(value) &&
        value >= 0 &&
        value <= 100
    ) &&
    totalWeight === 100 &&
    minimumScore >= 0 &&
    minimumScore <= 100;

  const updateWeight = (key: WeightKey, value: string) => {
    const parsed = Number(value);

    setWeights((current) => ({
      ...current,
      [key]: Number.isFinite(parsed) ? parsed : 0,
    }));
  };

  const handleReset = () => {
    setWeights({ ...DEFAULT_WEIGHTS });
    setMinimumScore(60);
  };

  // ============================================================
  // 4. BUILD BACKEND PAYLOAD
  // ============================================================

  const buildPayload = () => ({
    technical_skills: weights['Skills Match'],
    experience: weights.Experience,
    education: weights.Education,
    projects: weights.Projects,
    additional_requirements:
      weights['Certificates & Additional Requirements'],
    location_suitability: weights.Location,
    minimum_threshold: minimumScore,
  });

  // ============================================================
  // 5. SAVE CONFIGURATION
  // ============================================================

  const handleSave = async () => {
    if (!selectedJobId || !selectedJob) {
      toast.error('Please select a job.');
      return;
    }

    if (!selectedJob.role_code) {
      toast.error('Job role code is missing.');
      return;
    }

    if (!isValid) {
      toast.error('ATS weights must total exactly 100%.');
      return;
    }

    if (configLoading) {
      toast.error('Please wait until the configuration loads.');
      return;
    }

    setLoading(true);

    try {
      const payload = buildPayload();

      let response;

      if (configId && configStatus === 'draft') {
        // Update the existing draft.
        response = await api.put(
          `/ats-configurations/${configId}`,
          payload
        );
      } else {
        // Create a new version if no draft exists.
        // Approved configurations are never overwritten.
        response = await api.post('/ats-configurations/', {
          role: selectedJob.role_code,
          ...payload,
        });
      }

      const saved: ATSConfiguration = response.data;

      setConfigId(saved.id);
      setConfigStatus(saved.status);
      setConfigVersion(saved.version_number);

      toast.success(
        `ATS configuration saved as draft. Version ${saved.version_number}.`
      );
    } catch (error: any) {
      console.error('Failed to save ATS configuration', error);

      toast.error(
        error?.response?.data?.detail ||
          'ATS configuration was not saved.'
      );
    } finally {
      setLoading(false);
    }
  };

  // ============================================================
  // 6. SUBMIT CONFIGURATION FOR APPROVAL
  // ============================================================

  const handleSubmit = async () => {
    if (!configId || configStatus !== 'draft') {
      toast.error('Save a draft configuration first.');
      return;
    }

    setLoading(true);

    try {
      const response = await api.post(
        `/ats-configurations/${configId}/submit`
      );

      setConfigStatus(response.data.status);

      toast.success('ATS configuration submitted for approval.');
    } catch (error: any) {
      console.error('Failed to submit ATS configuration', error);

      toast.error(
        error?.response?.data?.detail ||
          'Unable to submit configuration.'
      );
    } finally {
      setLoading(false);
    }
  };

  // ============================================================
  // 7. UI
  // ============================================================

  return (
    <div className="w-full">

      <div className="page-header">
        <div>
          <h1>ATS Configuration</h1>

          <div className="sub">
            Configure role-specific scoring weights.
            The total must equal 100%.
          </div>
        </div>

        <div className="flex gap-8">
          <button
            className="btn btn-outline"
            onClick={handleReset}
            disabled={loading || configLoading}
          >
            Reset Defaults
          </button>

          <button
            className="btn btn-primary"
            onClick={handleSave}
            disabled={
              loading ||
              configLoading ||
              jobsLoading ||
              !selectedJobId ||
              !isValid
            }
          >
            {loading ? 'Saving…' : 'Save Configuration'}
          </button>
        </div>
      </div>

      {!selectedJobId && !jobsLoading && (
        <div className="alert alert-amber mb-20">
          <span className="alert-icon">⚠️</span>
          <span>
            No job is selected.{' '}
            <Link
              to="/jobs/new"
              style={{
                fontWeight: 700,
                textDecoration: 'underline',
              }}
            >
              Create a job first
            </Link>
            .
          </span>
        </div>
      )}

      <div className="stepper">
        <div className="step done">
          <div className="step-num">1</div>
          Job Details
        </div>

        <div className="step-line"></div>

        <div className="step active">
          <div className="step-num">2</div>
          ATS Configuration
        </div>

        <div className="step-line"></div>

        <div className="step">
          <div className="step-num">3</div>
          Screening
        </div>

        <div className="step-line"></div>

        <div className="step">
          <div className="step-num">4</div>
          Assessment
        </div>
      </div>

      <div className="card card-pad mb-16">
        <div className="field" style={{ marginBottom: 0 }}>
          <label htmlFor="ats-job-select">Job Opening</label>

          <select
            id="ats-job-select"
            value={selectedJobId}
            onChange={(event) =>
              setSelectedJobId(event.target.value)
            }
            disabled={jobsLoading || jobs.length === 0}
          >
            {jobs.length === 0 && (
              <option value="">No jobs available</option>
            )}

            {jobs.map((job) => (
              <option key={job.id} value={job.id}>
                {job.title || job.id}
              </option>
            ))}
          </select>

          <div className="text-xs text-slate mt-6">
            Select a job to load its saved ATS configuration.
            Configurations are stored against the job role code.
          </div>
        </div>
      </div>

      {configLoading && (
        <div className="alert alert-amber mb-16">
          Loading saved ATS configuration...
        </div>
      )}

      {configId !== null && !configLoading && (
        <div className="alert alert-amber mb-16">
          Configuration Version: <b>{configVersion}</b>
          {' | '}
          Status: <b>{configStatus?.toUpperCase()}</b>
        </div>
      )}

      <div className="grid-2">

        <div className="card card-pad">
          <div className="section-title">
            Scoring Criteria
          </div>

          {(Object.keys(DEFAULT_WEIGHTS) as WeightKey[]).map(
            (key) => (
              <div key={key} className="field">
                <div className="flex justify-between items-center">
                  <label htmlFor={`weight-${key}`}>
                    {key}
                  </label>

                  <b className="mono">
                    {weights[key]}%
                  </b>
                </div>

                <input
                  id={`weight-${key}`}
                  type="range"
                  min="0"
                  max="100"
                  step="1"
                  value={weights[key]}
                  disabled={configLoading || loading}
                  onChange={(event) =>
                    updateWeight(key, event.target.value)
                  }
                />
              </div>
            )
          )}

          <div className="divider"></div>

          <div className="flex justify-between items-center">
            <b>Total Weight</b>

            <b
              className="mono"
              style={{
                color:
                  totalWeight === 100
                    ? 'var(--green)'
                    : 'var(--red)',
              }}
            >
              {totalWeight}%
            </b>
          </div>

          <div className="text-xs text-slate mt-6" role="status">
            {totalWeight === 100
              ? 'Weights are balanced and ready to save.'
              : 'Adjust the criteria so the total equals exactly 100%.'}
          </div>
        </div>

        <div>
          <div className="card card-pad mb-16">
            <div className="section-title">
              Minimum Screening Score
            </div>

            <div className="flex justify-between items-center">
              <label htmlFor="minimum-score">
                Threshold
              </label>

              <b className="mono">
                {minimumScore}/100
              </b>
            </div>

            <input
              id="minimum-score"
              type="range"
              min="0"
              max="100"
              value={minimumScore}
              disabled={configLoading || loading}
              onChange={(event) =>
                setMinimumScore(Number(event.target.value))
              }
            />

            <p className="text-xs text-slate mt-8">
              This threshold is a screening aid.
              HR must review candidate evidence before making a decision.
            </p>
          </div>

          <div className="card card-pad">
            <div className="section-title">
              Candidate Data Requirements
            </div>

            <div className="alert alert-amber">
              <span className="alert-icon">⚠️</span>

              <span>
                Resume (PDF/DOCX) and reference photo (JPG/PNG)
                are required for the current candidate verification flow.
              </span>
            </div>

            <p className="text-sm text-slate mt-12">
              Confirm the photo collection purpose, consent wording,
              access permissions and retention period with the
              organisation before enabling biometric verification
              in production.
            </p>
          </div>
        </div>
      </div>

      <div className="flex gap-8 justify-end mt-20">
        <button
          className="btn btn-outline"
          onClick={() => navigate('/jobs')}
        >
          Back to Jobs
        </button>

        {configStatus === 'draft' && configId !== null && (
          <button
            className="btn btn-outline"
            onClick={handleSubmit}
            disabled={loading || configLoading}
          >
            {loading ? 'Processing…' : 'Submit for Approval'}
          </button>
        )}

        <button
          className="btn btn-primary"
          onClick={handleSave}
          disabled={
            loading ||
            configLoading ||
            jobsLoading ||
            !selectedJobId ||
            !isValid
          }
        >
          {loading ? 'Saving…' : 'Save ATS Configuration'}
        </button>
      </div>
    </div>
  );
}
