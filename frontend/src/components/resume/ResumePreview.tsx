import { Mail, Phone, MapPin, Globe, Linkedin, Github } from "lucide-react";

interface ResumeData {
  fullName: string;
  title: string;
  email: string;
  phone: string;
  location: string;
  linkedin: string;
  github: string;
  website: string;
  summary: string;
  experiences: Array<{
    id: string;
    company: string;
    role: string;
    startDate: string;
    endDate: string;
    bullets: string[];
  }>;
  education: Array<{
    id: string;
    school: string;
    degree: string;
    field: string;
    startYear: string;
    endYear: string;
    gpa?: string;
  }>;
  skills: string[];
  certifications: Array<{
    id: string;
    name: string;
    issuer: string;
    year: string;
  }>;
  projects: Array<{
    id: string;
    name: string;
    description: string;
    technologies: string;
    url?: string;
  }>;
  template?: string;
}

interface ResumePreviewProps {
  data?: ResumeData;
  resumeData?: ResumeData;
}

export default function ResumePreview(props: ResumePreviewProps) {
  const data = props.data || props.resumeData!;

  return (
    <div className="resume-a4 text-slate-900">
      {/* Header */}
      <div className="border-b-2 border-slate-800 pb-4 mb-4">
        <h1 className="text-[22px] font-bold tracking-tight text-slate-900">{data.fullName || "Your Name"}</h1>
        {data.title && (
          <div className="text-sm font-semibold text-indigo-700 mt-0.5">{data.title}</div>
        )}

        {/* Contact Row */}
        <div className="flex flex-wrap gap-x-3 gap-y-1 mt-2 text-[10px] text-slate-500">
          {data.email && (
            <span className="flex items-center gap-1">
              <Mail className="w-2.5 h-2.5" /> {data.email}
            </span>
          )}
          {data.phone && (
            <span className="flex items-center gap-1">
              <Phone className="w-2.5 h-2.5" /> {data.phone}
            </span>
          )}
          {data.location && (
            <span className="flex items-center gap-1">
              <MapPin className="w-2.5 h-2.5" /> {data.location}
            </span>
          )}
          {data.linkedin && (
            <span className="flex items-center gap-1">
              <Linkedin className="w-2.5 h-2.5" /> {data.linkedin}
            </span>
          )}
          {data.github && (
            <span className="flex items-center gap-1">
              <Github className="w-2.5 h-2.5" /> {data.github}
            </span>
          )}
          {data.website && (
            <span className="flex items-center gap-1">
              <Globe className="w-2.5 h-2.5" /> {data.website}
            </span>
          )}
        </div>
      </div>

      {/* Summary */}
      {data.summary && (
        <div className="mb-4">
          <h2 className="text-[10px] font-bold uppercase tracking-widest text-slate-500 border-b border-slate-200 pb-1 mb-2">
            Professional Summary
          </h2>
          <p className="text-[10.5px] text-slate-600 leading-relaxed">{data.summary}</p>
        </div>
      )}

      {/* Experience */}
      {data.experiences && data.experiences.length > 0 && (
        <div className="mb-4">
          <h2 className="text-[10px] font-bold uppercase tracking-widest text-slate-500 border-b border-slate-200 pb-1 mb-2">
            Work Experience
          </h2>
          <div className="space-y-3">
            {data.experiences.map((exp) => (
              <div key={exp.id}>
                <div className="flex justify-between items-start">
                  <div>
                    <div className="text-[12px] font-bold text-slate-800">{exp.role}</div>
                    <div className="text-[10.5px] font-semibold text-slate-600">{exp.company}</div>
                  </div>
                  <div className="text-[10px] text-slate-400 text-right whitespace-nowrap ml-4">
                    {exp.startDate} – {exp.endDate || "Present"}
                  </div>
                </div>
                {exp.bullets && exp.bullets.filter(Boolean).length > 0 && (
                  <ul className="list-disc pl-3.5 mt-1.5 space-y-0.5">
                    {exp.bullets.filter(Boolean).map((bullet, idx) => (
                      <li key={idx} className="text-[10px] text-slate-600 leading-relaxed">{bullet}</li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Education */}
      {data.education && data.education.length > 0 && (
        <div className="mb-4">
          <h2 className="text-[10px] font-bold uppercase tracking-widest text-slate-500 border-b border-slate-200 pb-1 mb-2">
            Education
          </h2>
          <div className="space-y-2">
            {data.education.map((edu) => (
              <div key={edu.id} className="flex justify-between items-start">
                <div>
                  <div className="text-[11.5px] font-bold text-slate-800">{edu.school}</div>
                  <div className="text-[10px] text-slate-500">
                    {edu.degree} {edu.field && `in ${edu.field}`}
                    {edu.gpa && ` · GPA: ${edu.gpa}`}
                  </div>
                </div>
                <div className="text-[10px] text-slate-400 whitespace-nowrap ml-4">
                  {edu.startYear} – {edu.endYear}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Skills */}
      {data.skills && data.skills.length > 0 && (
        <div className="mb-4">
          <h2 className="text-[10px] font-bold uppercase tracking-widest text-slate-500 border-b border-slate-200 pb-1 mb-2">
            Technical Skills
          </h2>
          <div className="flex flex-wrap gap-1">
            {data.skills.map((skill, idx) => (
              <span key={idx} className="text-[10px] bg-slate-100 text-slate-700 px-2 py-0.5 rounded">
                {skill}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Certifications */}
      {data.certifications && data.certifications.length > 0 && (
        <div className="mb-4">
          <h2 className="text-[10px] font-bold uppercase tracking-widest text-slate-500 border-b border-slate-200 pb-1 mb-2">
            Certifications
          </h2>
          <div className="space-y-1">
            {data.certifications.map((cert) => (
              <div key={cert.id} className="flex justify-between">
                <div>
                  <span className="text-[11px] font-semibold text-slate-700">{cert.name}</span>
                  {cert.issuer && <span className="text-[10px] text-slate-500"> · {cert.issuer}</span>}
                </div>
                {cert.year && <span className="text-[10px] text-slate-400">{cert.year}</span>}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Projects */}
      {data.projects && data.projects.length > 0 && (
        <div className="mb-4">
          <h2 className="text-[10px] font-bold uppercase tracking-widest text-slate-500 border-b border-slate-200 pb-1 mb-2">
            Projects
          </h2>
          <div className="space-y-2">
            {data.projects.map((proj) => (
              <div key={proj.id}>
                <div className="flex items-center gap-2">
                  <span className="text-[11.5px] font-bold text-slate-800">{proj.name}</span>
                  {proj.technologies && (
                    <span className="text-[9.5px] text-slate-400">· {proj.technologies}</span>
                  )}
                </div>
                {proj.description && (
                  <p className="text-[10px] text-slate-600 mt-0.5 leading-relaxed">{proj.description}</p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export type { ResumeData };
