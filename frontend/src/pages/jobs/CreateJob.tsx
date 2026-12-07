
import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

const splitSkills = (value: string) =>
  value
    .split(',')
    .map((skill) => skill.trim())
    .filter(Boolean);

export default function CreateJob() {
  const navigate = useNavigate();

  const [loading, setLoading] = useState(false);
  const [title, setTitle] = useState('');
  const [department, setDepartment] = useState('');
  const [location, setLocation] = useState('');
  const [employmentType, setEmploymentType] = useState('FULL_TIME');
  const [workMode, setWorkMode] = useState('Hybrid');

  const [experienceMin, setExperienceMin] = useState('0');
  const [experienceMax, setExperienceMax] = useState('3');

  const [salaryMinLpa, setSalaryMinLpa] = useState('');
  const [salaryMaxLpa, setSalaryMaxLpa] = useState('');

  const [education, setEducation] = useState('');
  const [description, setDescription] = useState('');
  const [requiredSkills, setRequiredSkills] = useState('');
  const [preferredSkills, setPreferredSkills] = useState('');

  const handleSave = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();

    const minExperience = Number(experienceMin);
    const maxExperience = Number(experienceMax);

    const minSalary =
      salaryMinLpa === ''
        ? null
        : Number(salaryMinLpa) * 100000;

    const maxSalary =
      salaryMaxLpa === ''
        ? null
        : Number(salaryMaxLpa) * 100000;

    if (
      minExperience < 0 ||
      maxExperience < minExperience
    ) {
      toast.error(
        'Check the experience range. Maximum experience must be greater than or equal to minimum experience.'
      );
      return;
    }

    if (
      minSalary !== null &&
      maxSalary !== null &&
      maxSalary < minSalary
    ) {
      toast.error(
        'Maximum salary must be greater than or equal to minimum salary.'
      );
      return;
    }

    // Required skills
    const skills = splitSkills(requiredSkills).map((name) => ({
      name,
      required: true,
    }));

    // Preferred skills
    const preferred = splitSkills(preferredSkills);

    setLoading(true);

    try {
      // Send job details to FastAPI backend
      const response = await api.post('/jobs/', {
        title: title.trim(),
        department: department.trim(),
        location: location.trim(),
        employment_type: employmentType,
        work_mode: workMode,

        // Send experience as numbers
        experience_min: Number(minExperience),
        experience_max: Number(maxExperience),

        // Salary converted from LPA to rupees
        salary_min: minSalary,
        salary_max: maxSalary,

        description: description.trim(),
        education: education.trim(),

        skills: skills,
        preferred_skills: preferred,

        required_certifications: [],
        responsibilities: [],
      });

      const jobId =
        response.data?.job?.id ||
        response.data?.id ||
        response.data?.job_id;

      toast.success('Job opening created successfully.');

      if (jobId) {
        navigate(
          `/ats-config?jobId=${encodeURIComponent(jobId)}`
        );
      } else {
        toast(
          'The API did not return a job ID, so ATS configuration was not opened.'
        );
        navigate('/jobs');
      }

    } catch (error: any) {
      console.error('Failed to create job', error);

      // Handle FastAPI validation errors safely
      const detail = error?.response?.data?.detail;

      let errorMessage =
        'Job could not be saved. Check the API and try again.';

      if (Array.isArray(detail)) {
        errorMessage = detail
          .map((item: any) => item.msg || 'Invalid field')
          .join(', ');
      } else if (typeof detail === 'string') {
        errorMessage = detail;
      }

      toast.error(errorMessage);

    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Create Job Opening</h1>
          <div className="sub">
            Define the role requirements before configuring ATS screening.
          </div>
        </div>

        <button
          className="btn btn-outline"
          onClick={() => navigate('/jobs')}
          disabled={loading}
        >
          Cancel
        </button>
      </div>

      <div className="stepper">
        <div className="step active">
          <div className="step-num">1</div>
          Job Details
        </div>
        <div className="step-line"></div>
        <div className="step">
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

      <form onSubmit={handleSave}>
        <div className="grid-2">
          <div className="card card-pad">
            <div className="section-title">Job Details</div>

            <div className="form-grid">
              <div className="field">
                <label htmlFor="job-title">Job Title *</label>
                <input
                  id="job-title"
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  placeholder="e.g. Python Developer"
                  required
                />
              </div>

              <div className="field">
                <label htmlFor="job-department">Department *</label>
                <input
                  id="job-department"
                  value={department}
                  onChange={(event) => setDepartment(event.target.value)}
                  placeholder="e.g. Engineering"
                  required
                />
              </div>

              <div className="field">
                <label htmlFor="job-location">Location *</label>
                <input
                  id="job-location"
                  value={location}
                  onChange={(event) => setLocation(event.target.value)}
                  placeholder="e.g. Hyderabad, India"
                  required
                />
              </div>

              <div className="field">
                <label htmlFor="employment-type">Employment Type *</label>
                <select
                  id="employment-type"
                  value={employmentType}
                  onChange={(event) => setEmploymentType(event.target.value)}
                >
                  <option value="FULL_TIME">Full-time</option>
                  <option value="PART_TIME">Part-time</option>
                  <option value="CONTRACT">Contract</option>
                  <option value="INTERNSHIP">Internship</option>
                </select>
              </div>

              <div className="field">
                <label htmlFor="work-mode">Work Mode *</label>
                <select
                  id="work-mode"
                  value={workMode}
                  onChange={(event) => setWorkMode(event.target.value)}
                >
                  <option value="Office">Office</option>
                  <option value="Hybrid">Hybrid</option>
                  <option value="Remote">Remote</option>
                </select>
              </div>

              <div className="field">
                <label htmlFor="experience-min">
                  Minimum Experience (years)
                </label>
                <input
                  id="experience-min"
                  type="number"
                  min="0"
                  value={experienceMin}
                  onChange={(event) => setExperienceMin(event.target.value)}
                />
              </div>

              <div className="field">
                <label htmlFor="experience-max">
                  Maximum Experience (years)
                </label>
                <input
                  id="experience-max"
                  type="number"
                  min="0"
                  value={experienceMax}
                  onChange={(event) => setExperienceMax(event.target.value)}
                />
              </div>

              <div className="field">
                <label htmlFor="salary-min">Minimum Salary (LPA)</label>
                <input
                  id="salary-min"
                  type="number"
                  min="0"
                  step="0.1"
                  value={salaryMinLpa}
                  onChange={(event) => setSalaryMinLpa(event.target.value)}
                  placeholder="e.g. 6"
                />
              </div>

              <div className="field">
                <label htmlFor="salary-max">Maximum Salary (LPA)</label>
                <input
                  id="salary-max"
                  type="number"
                  min="0"
                  step="0.1"
                  value={salaryMaxLpa}
                  onChange={(event) => setSalaryMaxLpa(event.target.value)}
                  placeholder="e.g. 10"
                />
              </div>

              <div className="field" style={{ gridColumn: '1 / -1' }}>
                <label htmlFor="education">
                  Education Requirements
                </label>
                <input
                  id="education"
                  value={education}
                  onChange={(event) => setEducation(event.target.value)}
                  placeholder="e.g. B.Tech or equivalent"
                />
              </div>
            </div>

            <div className="field">
              <label htmlFor="job-description">Job Description *</label>
              <textarea
                id="job-description"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
                rows={7}
                required
                placeholder="Describe responsibilities, qualifications and expectations…"
              />
            </div>

            <div className="field">
              <label htmlFor="required-skills">Required Skills</label>
              <input
                id="required-skills"
                value={requiredSkills}
                onChange={(event) => setRequiredSkills(event.target.value)}
                placeholder="Python, FastAPI, PostgreSQL"
              />
              <div className="text-xs text-slate mt-6">
                Separate skills with commas.
              </div>
            </div>

            <div className="field">
              <label htmlFor="preferred-skills">Preferred Skills</label>
              <input
                id="preferred-skills"
                value={preferredSkills}
                onChange={(event) => setPreferredSkills(event.target.value)}
                placeholder="AWS, Docker, CI/CD"
              />
            </div>

            <div className="flex gap-8 justify-end mt-16">
              <button
                type="button"
                className="btn btn-outline"
                onClick={() => navigate('/jobs')}
                disabled={loading}
              >
                Cancel
              </button>

              <button
                type="submit"
                className="btn btn-primary"
                disabled={loading}
              >
                {loading
                  ? 'Saving job…'
                  : 'Save Job & Configure ATS →'}
              </button>
            </div>
          </div>

          <div>
            <div className="card card-pad mb-16">
              <div className="section-title">Job Preview</div>

              <h3 style={{ fontSize: '18px' }}>
                {title || 'Your job title'}
              </h3>

              <p className="text-sm text-slate mt-6">
                {department || 'Department'} · {location || 'Location'}
              </p>

              <div className="divider"></div>

              <p className="text-sm" style={{ whiteSpace: 'pre-wrap' }}>
                {description || 'Your job description will appear here.'}
              </p>

              <div className="text-xs text-slate mt-12">
                Experience: {experienceMin || '0'}–{experienceMax || '—'} years
                {salaryMinLpa || salaryMaxLpa
                  ? ` · Salary: ${salaryMinLpa || '—'}–${salaryMaxLpa || '—'} LPA`
                  : ''}
              </div>
            </div>

            <div className="card card-pad">
              <div className="section-title">Before Publishing</div>

              <ul
                className="text-sm text-slate"
                style={{ paddingLeft: '18px', lineHeight: 1.9 }}
              >
                <li>Use clear, job-specific required skills.</li>
                <li>Confirm experience and salary ranges with the hiring team.</li>
                <li>Review the generated ATS weights before screening.</li>
                <li>Do not treat an AI score as the final hiring decision.</li>
              </ul>
            </div>
          </div>
        </div>
      </form>
    </div>
  );
}
