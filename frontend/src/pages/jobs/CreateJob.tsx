import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

const splitSkills = (value: string) => {
  const seen = new Set<string>();
  return value.split(',').map((skill) => skill.trim()).filter((skill) => {
    const key = skill.toLocaleLowerCase();
    if (!skill || seen.has(key)) return false;
    seen.add(key);
    return true;
  });
};

export default function CreateJob() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [title, setTitle] = useState('');
  const [department, setDepartment] = useState('');
  const [location, setLocation] = useState('');
  const [employmentType, setEmploymentType] = useState('FULL_TIME');
  const [experienceMin, setExperienceMin] = useState('');
  const [experienceMax, setExperienceMax] = useState('');
  const [salaryMinLpa, setSalaryMinLpa] = useState('');
  const [salaryMaxLpa, setSalaryMaxLpa] = useState('');
  const [education, setEducation] = useState('');
  const [description, setDescription] = useState('');
  const [requiredSkills, setRequiredSkills] = useState('');
  const [preferredSkills, setPreferredSkills] = useState('');

  const handleSave = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const minExperience = experienceMin.trim() === '' ? null : Number(experienceMin);
    const maxExperience = experienceMax.trim() === '' ? null : Number(experienceMax);
    const minSalaryLpa = salaryMinLpa === '' ? null : Number(salaryMinLpa);
    const maxSalaryLpa = salaryMaxLpa === '' ? null : Number(salaryMaxLpa);
    const minSalary = minSalaryLpa === null ? null : Math.round(minSalaryLpa * 100000);
    const maxSalary = maxSalaryLpa === null ? null : Math.round(maxSalaryLpa * 100000);

    if (
      (minExperience !== null && (!Number.isFinite(minExperience) || !Number.isInteger(minExperience) || minExperience < 0))
      || (maxExperience !== null && (!Number.isFinite(maxExperience) || !Number.isInteger(maxExperience) || maxExperience < 0))
      || (minExperience !== null && maxExperience !== null && maxExperience < minExperience)
    ) {
      toast.error('Check the experience range. Values must be non-negative and the maximum must not be below the minimum.');
      return;
    }
    if (
      (minSalaryLpa !== null && (!Number.isFinite(minSalaryLpa) || minSalaryLpa < 0))
      || (maxSalaryLpa !== null && (!Number.isFinite(maxSalaryLpa) || maxSalaryLpa < 0))
      || (minSalary !== null && maxSalary !== null && maxSalary < minSalary)
    ) {
      toast.error('Check the salary range. Values must be non-negative and the maximum must not be below the minimum.');
      return;
    }
    if (!title.trim() || !department.trim() || !location.trim() || !description.trim()) {
      toast.error('Complete the required job details before saving.');
      return;
    }

    // The backend ATS schema treats each job.skills item as a scored requirement.
    // Preferred skills stay in the posting description and are never sent as ATS criteria.
    const requiredSkillNames = splitSkills(requiredSkills);
    const requiredSkillKeys = new Set(requiredSkillNames.map((skill) => skill.toLocaleLowerCase()));
    const preferredSkillNames = splitSkills(preferredSkills)
      .filter((skill) => !requiredSkillKeys.has(skill.toLocaleLowerCase()));
    const skills = requiredSkillNames.map((name) => ({
      name,
      aliases: [],
      importance: 5,
    }));
    const preferredSkillNote = preferredSkillNames.length
      ? `Preferred skills (not ATS-scored): ${preferredSkillNames.join(', ')}`
      : '';
    const jobDescription = [description.trim(), preferredSkillNote]
      .filter(Boolean)
      .join('\n\n');

    setLoading(true);
    try {
      const response = await api.post('/jobs/', {
        title: title.trim(),
        department: department.trim(),
        location: location.trim(),
        employment_type: employmentType,
        experience_min: minExperience,
        experience_max: maxExperience,
        salary_min: minSalary,
        salary_max: maxSalary,
        description: jobDescription,
        education: education.trim(),
        skills,
      });

      const jobId = response.data?.job?.id || response.data?.id || response.data?.job_id;
      toast.success('Job opening created successfully.');

      if (jobId) {
        navigate(`/ats-config?jobId=${encodeURIComponent(jobId)}`);
      } else {
        toast('The API did not return a job ID, so ATS configuration was not opened.');
        navigate('/jobs');
      }
    } catch (error: any) {
      console.error('Failed to create job', error);
      toast.error(error?.response?.data?.detail || 'Job could not be saved. Check the API and try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full">
      <div className="page-header">
        <div>
          <h1>Create Job Opening</h1>
          <div className="sub">Define the role requirements before configuring ATS screening.</div>
        </div>
        <button className="btn btn-outline" onClick={() => navigate('/jobs')} disabled={loading}>Cancel</button>
      </div>

      <div className="stepper">
        <div className="step active"><div className="step-num">1</div>Job Details</div>
        <div className="step-line"></div>
        <div className="step"><div className="step-num">2</div>ATS Configuration</div>
        <div className="step-line"></div>
        <div className="step"><div className="step-num">3</div>Screening</div>
        <div className="step-line"></div>
        <div className="step"><div className="step-num">4</div>Assessment</div>
      </div>

      <form onSubmit={handleSave}>
        <div className="grid-2">
          <div className="card card-pad">
            <div className="section-title">Job Details</div>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="job-title">Job Title *</label>
                <input id="job-title" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="e.g. Python Developer" required />
              </div>
              <div className="field">
                <label htmlFor="job-department">Department *</label>
                <input id="job-department" value={department} onChange={(event) => setDepartment(event.target.value)} placeholder="e.g. Engineering" required />
              </div>
              <div className="field">
                <label htmlFor="job-location">Location *</label>
                <input id="job-location" value={location} onChange={(event) => setLocation(event.target.value)} placeholder="e.g. Hyderabad, India" required />
              </div>
              <div className="field">
                <label htmlFor="employment-type">Employment Type *</label>
                <select id="employment-type" value={employmentType} onChange={(event) => setEmploymentType(event.target.value)}>
                  <option value="FULL_TIME">Full-time</option>
                  <option value="PART_TIME">Part-time</option>
                  <option value="CONTRACT">Contract</option>
                  <option value="INTERNSHIP">Internship</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="experience-min">Minimum Experience (years)</label>
                <input id="experience-min" type="number" min="0" step="1" value={experienceMin} onChange={(event) => setExperienceMin(event.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="experience-max">Maximum Experience (years)</label>
                <input id="experience-max" type="number" min="0" step="1" value={experienceMax} onChange={(event) => setExperienceMax(event.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="salary-min">Minimum Salary (LPA)</label>
                <input id="salary-min" type="number" min="0" step="0.1" value={salaryMinLpa} onChange={(event) => setSalaryMinLpa(event.target.value)} placeholder="e.g. 6" />
              </div>
              <div className="field">
                <label htmlFor="salary-max">Maximum Salary (LPA)</label>
                <input id="salary-max" type="number" min="0" step="0.1" value={salaryMaxLpa} onChange={(event) => setSalaryMaxLpa(event.target.value)} placeholder="e.g. 10" />
              </div>
              <div className="field" style={{gridColumn: '1 / -1'}}>
                <label htmlFor="education">Education Requirements</label>
                <input id="education" value={education} onChange={(event) => setEducation(event.target.value)} placeholder="e.g. B.Tech or equivalent" />
              </div>
            </div>

            <div className="field">
              <label htmlFor="job-description">Job Description *</label>
              <textarea id="job-description" value={description} onChange={(event) => setDescription(event.target.value)} rows={7} required placeholder="Describe responsibilities, qualifications and expectations…" />
              <div className="text-xs text-slate mt-6">{description.trim().length.toLocaleString('en-IN')} characters · Include role responsibilities, essential qualifications and expected outcomes.</div>
              <div className="text-xs text-slate mt-6">
                This is the source job description. Its skills, experience, education and location are carried into ATS Configuration automatically. If this role has no approved JD yet, ATS Configuration can generate a job-specific JD draft from these saved details for one-time HR review and approval. You do not need to enter the requirements again. This form currently accepts pasted text, not PDF/DOCX uploads.
              </div>
            </div>
            <div className="field">
              <label htmlFor="required-skills">Required Skills</label>
              <input id="required-skills" value={requiredSkills} onChange={(event) => setRequiredSkills(event.target.value)} placeholder="Python, FastAPI, PostgreSQL" />
              <div className="text-xs text-slate mt-6">Separate skills with commas. These are sent as required ATS criteria and can contribute to the technical-skills score.</div>
            </div>
            <div className="field">
              <label htmlFor="preferred-skills">Preferred Skills (not scored yet)</label>
              <input id="preferred-skills" value={preferredSkills} onChange={(event) => setPreferredSkills(event.target.value)} placeholder="AWS, Docker, CI/CD" />
              <div className="text-xs text-slate mt-6">Saved in the job-posting description for context only. Preferred skills are not passed to ATS scoring. If a skill appears in both lists, Required takes precedence.</div>
            </div>
            <div className="flex gap-8 justify-end mt-16">
              <button type="button" className="btn btn-outline" onClick={() => navigate('/jobs')} disabled={loading}>Cancel</button>
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? 'Saving job…' : 'Save Job & Configure ATS →'}
              </button>
            </div>
          </div>

          <div>
            <div className="card card-pad mb-16">
              <div className="section-title">Job Preview</div>
              <h3 style={{fontSize: '18px'}}>{title || 'Your job title'}</h3>
              <p className="text-sm text-slate mt-6">{department || 'Department'} · {location || 'Location'}</p>
              <div className="divider"></div>
              <p className="text-sm" style={{whiteSpace: 'pre-wrap'}}>{description || 'Your job description will appear here.'}</p>
              <div className="text-xs text-slate mt-12">
                Experience: {experienceMin || 'Not specified'}–{experienceMax || 'Not specified'} years
                {salaryMinLpa || salaryMaxLpa ? ` · Salary: ${salaryMinLpa || '—'}–${salaryMaxLpa || '—'} LPA` : ''}
              </div>
              <div className="divider"></div>
              <div className="text-sm font-semibold">Required skills · ATS-scored</div>
              <div className="flex flex-wrap gap-6 mt-8">
                {splitSkills(requiredSkills).length
                  ? splitSkills(requiredSkills).map((skill) => <span className="badge badge-blue" key={skill}>{skill}</span>)
                  : <span className="text-xs text-slate">No required skills added.</span>}
              </div>
              <div className="text-sm font-semibold mt-12">Preferred skills · not scored</div>
              <div className="flex flex-wrap gap-6 mt-8">
                {splitSkills(preferredSkills).filter((skill) => !new Set(splitSkills(requiredSkills).map((item) => item.toLocaleLowerCase())).has(skill.toLocaleLowerCase())).length
                  ? splitSkills(preferredSkills)
                    .filter((skill) => !new Set(splitSkills(requiredSkills).map((item) => item.toLocaleLowerCase())).has(skill.toLocaleLowerCase()))
                    .map((skill) => <span className="badge badge-gray" key={skill}>{skill}</span>)
                  : <span className="text-xs text-slate">No preferred skills added.</span>}
              </div>
              <div className="alert alert-indigo mt-16">
                New jobs stay in Draft until the job-specific JD and ATS scoring configuration are approved. Your saved job details carry forward; you should not need to re-enter them.
              </div>
            </div>
            <div className="card card-pad">
              <div className="section-title">Before Publishing</div>
              <ul className="text-sm text-slate" style={{paddingLeft: '18px', lineHeight: 1.9}}>
                <li>Use Required Skills only for mandatory screening criteria; keep optional items in Preferred Skills.</li>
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
