// @ts-nocheck
export const legacyHelpers: any = (() => {

/* ===== HELPERS ===== */
function ring(pct,size,color,big,sub){
  const r=size/2-7,c=2*Math.PI*r,off=c*(1-pct/100),fs=big?size*0.30:size*0.26;
  return `<div class="ring-wrap" style="width:${size}px;height:${size}px;">
    <svg width="${size}" height="${size}">
      <circle cx="${size/2}" cy="${size/2}" r="${r}" stroke="#EDEBE4" stroke-width="7" fill="none"/>
      <circle cx="${size/2}" cy="${size/2}" r="${r}" stroke="${color}" stroke-width="7" fill="none"
        stroke-linecap="round" stroke-dasharray="${c}" stroke-dashoffset="${off}"
        transform="rotate(-90 ${size/2} ${size/2})"/>
    </svg>
    <div class="ring-num"><span class="n mono" style="font-size:${fs}px;color:var(--ink)">${pct}</span>${sub?`<span class="d">${sub}</span>`:''}</div>
  </div>`;
}
function radar(labels,values,color){
  const n=labels.length,size=200,cx=size/2,cy=size/2,R=72;
  const pt=(i,val)=>{const ang=(Math.PI*2*i/n)-Math.PI/2,rr=R*(val/100);return[cx+rr*Math.cos(ang),cy+rr*Math.sin(ang)];};
  const gp=(scale)=>{let s='';for(let i=0;i<n;i++){const ang=(Math.PI*2*i/n)-Math.PI/2;s+=(cx+R*scale*Math.cos(ang))+','+(cy+R*scale*Math.sin(ang))+' ';}return s.trim();};
  const poly=values.map((v,i)=>pt(i,v).join(',')).join(' ');
  let lsvg='';labels.forEach((l,i)=>{const ang=(Math.PI*2*i/n)-Math.PI/2,lx=cx+(R+22)*Math.cos(ang),ly=cy+(R+22)*Math.sin(ang);lsvg+=`<text x="${lx}" y="${ly}" font-size="10" fill="#5B6272" text-anchor="middle" font-family="Inter">${l}</text>`;});
  let grids='';[0.25,0.5,0.75,1].forEach(s=>{grids+=`<polygon points="${gp(s)}" fill="none" stroke="#E3E1DA" stroke-width="1"/>`;});
  return `<svg width="${size}" height="${size+10}">${grids}<polygon points="${poly}" fill="${color}22" stroke="${color}" stroke-width="2"/>
    ${values.map((v,i)=>{const[x,y]=pt(i,v);return`<circle cx="${x}" cy="${y}" r="3" fill="${color}"/>`;}).join('')}${lsvg}</svg>`;
}
function kpi(val,lbl,delta,dir){return `<div class="kpi"><div class="val">${val}</div><div class="lbl">${lbl}</div>${delta?`<div class="delta ${dir}">${delta}</div>`:''}</div>`;}
function vbar(lbl,val,h){return `<div class="vbar-col"><div class="vbar-val">${val}</div><div class="vbar" style="height:${h}%"></div><div class="vbar-lbl">${lbl}</div></div>`;}
function hbar(lbl,val,pct,color){return `<div class="hbar-row"><div class="hbar-label">${lbl}</div><div class="hbar-track"><div class="hbar-fill" style="width:${pct}%;${color?'background:'+color:''}"></div></div><div class="hbar-val">${val}</div></div>`;}
function pipeRow(lbl,val,pct,color){return `<div class="mb-12"><div class="flex justify-between text-sm mb-8" style="margin-bottom:4px;"><span>${lbl}</span><b class="mono">${val}</b></div><div class="hbar-track" style="height:10px;"><div class="hbar-fill" style="width:${Math.max(pct,2)}%;background:${color};height:10px;"></div></div></div>`;}
function scoreRow(lbl,val,max){const pct=Math.round(val/max*100);return `<div class="mb-12"><div class="flex justify-between text-sm" style="margin-bottom:4px;"><span>${lbl}</span><b class="mono">${val}/${max}</b></div><div class="hbar-track" style="height:7px;"><div class="hbar-fill" style="width:${pct}%;background:var(--gold);height:7px;"></div></div></div>`;}
function catBadge(cat){const m={Strong:'badge-green',Good:'badge-gold',Moderate:'badge-amber',Low:'badge-red'};return `<span class="badge ${m[cat]||'badge-gray'}">${cat}</span>`;}
function prefCard(rank,weight,factors,color){return `<div class="pref-card"><div class="pref-drag">⠿</div><div class="pref-rank">${rank}</div><div class="pref-body"><div class="flex justify-between items-center"><b style="font-size:13px;">Preference ${rank}</b><div class="flex gap-8"><button class="btn btn-ghost btn-sm">Edit</button><button class="btn btn-ghost btn-sm" style="color:var(--red);">✕</button></div></div><div class="flex gap-6 mt-8" style="flex-wrap:wrap;">${factors.map(f=>`<span class="tag">${f}</span>`).join('')}</div><div class="weight-bar"><div class="weight-bar-fill" style="width:${weight}%;background:${color};"></div></div></div><div class="pref-weight">${weight}%<span class="l">weight</span></div></div>`;}
function stepEl(n,l,state){return `<div class="step ${state}"><div class="step-num">${state==='done'?'✓':n}</div>${l}</div>`;}
function stepLine(){return `<div class="step-line"></div>`;}
function tag(t){return `<span class="tag">${t}<span class="x">✕</span></span>`;}

/* ===== MODE SWITCH ===== */
function setMode(m){}

/* ===== HR NAV ===== */
const crumbMap={
  dashboard:'Dashboard',jobs:'Recruitment / Create Job',screeningConfig:'Recruitment / ATS Configuration',
  candidates:'Recruitment / Candidates & ATS Results',assessmentSetup:'Assessment / Generate Questions',
  invitations:'Assessment / Send Invitations',liveMonitoring:'Exam / Live Monitoring',
  proctoringReview:'Exam / Proctoring Review',finalReview:'Final Decision / Scores',
  hrInterview:'Final Decision / HR Interviews',decisions:'Final Decision / HR Decisions',
  analytics:'Insights / Analytics',settings:'Settings',candidateProfile:'Candidates / Profile'
};

function showHR(id){ if((window as any).showHR) (window as any).showHR(id); }

/* ===== CANDIDATE DATA ===== */
const CANDS=[
  {name:'Jaswanth Varma',score:94,skills:96,exp:92,loc:'Hyderabad',cert:'CBAP',years:'5.8 yrs',cat:'Strong',status:'Invited',final:93},
  {name:'Harika Rao',score:91,skills:94,exp:88,loc:'Bengaluru',cert:'ECBA',years:'5.2 yrs',cat:'Strong',status:'Invited',final:89},
  {name:'Priya Sharma',score:87,skills:89,exp:86,loc:'Hyderabad',cert:'CBAP',years:'6.1 yrs',cat:'Strong',status:'Invited',final:86},
  {name:'Venkat Raman',score:84,skills:86,exp:82,loc:'Bengaluru',cert:'PMP',years:'4.9 yrs',cat:'Strong',status:'Screened',final:83},
  {name:'Sandeep Kumar',score:78,skills:79,exp:76,loc:'Hyderabad',cert:'Six Sigma',years:'4.2 yrs',cat:'Good',status:'Screened',final:75},
  {name:'Ananya Reddy',score:89,skills:91,exp:87,loc:'Hyderabad',cert:'CBAP',years:'5.0 yrs',cat:'Strong',status:'Invited',final:86},
  {name:'Karthik Raju',score:75,skills:77,exp:74,loc:'Visakhapatnam',cert:'PMI-PBA',years:'4.5 yrs',cat:'Good',status:'Screened',final:72},
  {name:'Divya Teja',score:81,skills:83,exp:80,loc:'Bengaluru',cert:'CSM',years:'4.0 yrs',cat:'Good',status:'Screened',final:80},
];

/* ===== HR SCREENS ===== */
const HR={};

HR.dashboard=()=>`
  <div class="page-header">
    <div><h1>Good morning, Priya 👋</h1><div class="sub">Here's your hiring overview — ${new Date().toLocaleDateString('en-IN',{day:'numeric',month:'long',year:'numeric'})}</div></div>
    <div class="flex gap-8"><button class="btn btn-outline" onclick="showHR('analytics')">📊 Analytics</button><button class="btn btn-primary" onclick="showHR('jobs')">+ Create Job</button></div>
  </div>

  <div class="kpi-grid">
    ${kpi('4,012','Total Applicants','+8% vs last month','up')}
    ${kpi('3,400','ATS Screened','85% processed','up')}
    ${kpi('486','Strong Match','Score ≥ 80','up')}
    ${kpi('50','Assessment Sent','Invitations dispatched','')}
    ${kpi('37','Exams Completed','74% completion rate','up')}
    ${kpi('14','Recommended','AI + HR final list','up')}
  </div>

  <div class="grid-2 mb-20">
    <div class="card card-pad">
      <div class="section-title">Recruitment Pipeline <span class="hint">All active jobs</span></div>
      ${pipeRow('Applied','4,012',100,'var(--indigo)')}
      ${pipeRow('ATS Screened','3,400',85,'var(--indigo)')}
      ${pipeRow('Strong + Good Match','1,120',28,'var(--gold)')}
      ${pipeRow('Assessment Invited','50',1.2,'var(--amber)')}
      ${pipeRow('Exams Completed','37',0.9,'var(--green)')}
      ${pipeRow('Final Recommended','14',0.3,'var(--green)')}
    </div>
    <div class="card card-pad">
      <div class="section-title">ATS Score Distribution</div>
      <div class="vbars">
        ${vbar('0–20','12',6)}${vbar('21–40','58',22)}${vbar('41–60','410',55)}${vbar('61–80','1,240',85)}${vbar('81–100','486',100)}
      </div>
      <div class="flex justify-between mt-8 text-xs text-slate"><span>Score Range</span><span>Candidates</span></div>
    </div>
  </div>

  <div class="grid-3">
    <div class="card card-pad">
      <div class="section-title">Candidates by Location</div>
      ${hbar('Hyderabad','1,240',100)}${hbar('Bengaluru','980',79)}${hbar('Pune','610',49)}${hbar('Remote','1,182',95)}
    </div>
    <div class="card card-pad">
      <div class="section-title">Top Skills Detected</div>
      ${hbar('SQL','2,410',100)}${hbar('Python','1,890',78)}${hbar('Power BI','1,120',46)}${hbar('Stakeholder Mgmt','980',41)}
    </div>
    <div class="card card-pad">
      <div class="section-title">Active Jobs</div>
      ${[['Senior Business Analyst','4,012 applicants','var(--gold)'],['Frontend Developer','1,820 applicants','var(--indigo)'],['Data Scientist','930 applicants','var(--green)']].map(([t,s,c])=>`<div class="check-row"><div><div style="font-weight:600;font-size:13px;">${t}</div><div class="text-xs text-slate mt-6">${s}</div></div><span class="badge badge-indigo">Open</span></div>`).join('')}
      <button class="btn btn-ghost btn-sm mt-12" onclick="showHR('jobs')">+ Post New Job →</button>
    </div>
  </div>
`;

HR.jobs=()=>`
  <div class="page-header">
    <div><h1>Create Job Opening</h1><div class="sub">Define the role — this feeds AI screening, ATS scoring & question generation</div></div>
    <div class="flex gap-8"><button class="btn btn-outline">Save Draft</button><button class="btn btn-primary" onclick="showHR('screeningConfig')">Continue → Configure ATS</button></div>
  </div>

  <div class="stepper">
    ${stepEl(1,'Job Details','active')}${stepLine()}${stepEl(2,'ATS Configuration','')}${stepLine()}${stepEl(3,'Run Screening','')}${stepLine()}${stepEl(4,'Assessment','')}
  </div>

  <div class="grid-2">
    <div class="card card-pad">
      <div class="section-title">Job Details</div>
      <div class="form-grid">
        <div class="field"><label>Job Title *</label><input value="Senior Business Analyst" placeholder="e.g. Senior Business Analyst"/></div>
        <div class="field"><label>Department *</label><select><option>Analytics & Insights</option><option>Product</option><option>Engineering</option><option>HR</option></select></div>
        <div class="field"><label>Location *</label><input value="Hyderabad, India (Hybrid)"/></div>
        <div class="field"><label>Employment Type</label><select><option>Full-time</option><option>Part-time</option><option>Contract</option><option>Internship</option></select></div>
        <div class="field"><label>Experience Range</label><input value="4 – 7 years"/></div>
        <div class="field"><label>Education</label><input value="B.Tech / MBA preferred"/></div>
        <div class="field"><label>Salary Range (LPA)</label><input value="12 – 20 LPA"/></div>
        <div class="field"><label>Application Deadline</label><input type="date"/></div>
      </div>
      <div class="field"><label>Job Description *</label>
        <textarea>We are looking for a Senior Business Analyst to lead requirement gathering, stakeholder workshops, and data-driven decision support across our analytics platform. You will translate business needs into functional specs, partner with engineering and design, and own reporting dashboards end-to-end.</textarea>
      </div>
      <div class="form-grid">
        <div class="field"><label>Required Skills</label>
          <div class="tag-input">${['SQL','Power BI','Stakeholder Mgmt','Agile/JIRA','Requirement Gathering'].map(t=>tag(t)).join('')}<input style="border:none;outline:none;font-size:12px;flex:1;min-width:80px;" placeholder="Add skill…"/></div>
        </div>
        <div class="field"><label>Preferred Skills</label>
          <div class="tag-input">${['Python','Tableau','A/B Testing'].map(t=>tag(t)).join('')}<input style="border:none;outline:none;font-size:12px;flex:1;min-width:80px;" placeholder="Add skill…"/></div>
        </div>
      </div>
    </div>
    <div>
      <div class="card card-pad mb-16" style="height:fit-content;">
        <div class="section-title">Live Preview</div>
        <h3 style="font-size:17px;">Senior Business Analyst</h3>
        <div class="text-sm text-slate mt-6">Hyderabad (Hybrid) · Full-time · 4–7 yrs · 12–20 LPA</div>
        <div class="divider"></div>
        <div class="text-xs text-slate mb-8 font-bold" style="text-transform:uppercase;letter-spacing:.04em;">Required Skills</div>
        <div class="flex gap-6" style="flex-wrap:wrap;">${['SQL','Power BI','Stakeholder Mgmt','Req. Gathering','Agile/JIRA'].map(t=>`<span class="badge badge-indigo">${t}</span>`).join('')}</div>
        <div class="divider"></div>
        <div class="alert alert-indigo"><span class="alert-icon">🤖</span><span>AI will parse this JD to extract competencies and auto-generate assessment questions after screening.</span></div>
      </div>
      <div class="card card-pad" style="height:fit-content;">
        <div class="section-title">What happens next?</div>
        <div style="font-size:12.5px;color:var(--slate);line-height:2;">
          <div>✅ <b style="color:var(--ink);">Step 1:</b> Job posted & AI parses JD</div>
          <div>✅ <b style="color:var(--ink);">Step 2:</b> Set ATS preferences & weights</div>
          <div>⬜ <b style="color:var(--ink);">Step 3:</b> Candidates apply with Resume + Photo</div>
          <div>⬜ <b style="color:var(--ink);">Step 4:</b> AI scores & ranks all applicants</div>
          <div>⬜ <b style="color:var(--ink);">Step 5:</b> HR reviews & sends assessment links</div>
        </div>
      </div>
    </div>
  </div>
`;

HR.screeningConfig=()=>`
  <div class="page-header">
    <div><h1>ATS Configuration</h1><div class="sub">Set scoring weights for <b>Senior Business Analyst</b> — drag to reorder, weights auto-balance to 100%</div></div>
    <div class="flex gap-8"><button class="btn btn-outline">Reset to Default</button><button class="btn btn-primary" onclick="showHR('candidates')">Start Screening →</button></div>
  </div>
  <div class="stepper">${stepEl(1,'Job Details','done')}${stepLine()}${stepEl(2,'ATS Configuration','active')}${stepLine()}${stepEl(3,'Run Screening','')}${stepLine()}${stepEl(4,'Assessment','')}</div>

  <div class="grid-2">
    <div>
      ${prefCard(1,30,['Skills Match','Keyword Overlap','Certifications'],'var(--gold)')}
      ${prefCard(2,25,['Experience','Domain Relevance','Projects'],'#C9A24A')}
      ${prefCard(3,20,['Education','Degree Relevance','Institutions'],'#D6B876')}
      ${prefCard(4,15,['Location','Availability','Notice Period'],'#E2CB9C')}
      ${prefCard(5,10,['AI Semantic Match','Culture Fit','Communication'],'#EEDFC0')}
      <button class="btn btn-outline w-full" style="justify-content:center;border-style:dashed;">+ Add Preference Category</button>
    </div>
    <div>
      <div class="card card-pad mb-16">
        <div class="section-title">Weight Distribution</div>
        <div class="total-bar">
          <div style="width:30%;background:var(--gold);"></div>
          <div style="width:25%;background:#C9A24A;"></div>
          <div style="width:20%;background:#D6B876;"></div>
          <div style="width:15%;background:#E2CB9C;"></div>
          <div style="width:10%;background:#EEDFC0;"></div>
        </div>
        <div class="mono text-sm" style="line-height:2.2;">
          <div class="flex justify-between"><span>Skills, Keywords, Certifications</span><b>30%</b></div>
          <div class="flex justify-between"><span>Experience, Domain, Projects</span><b>25%</b></div>
          <div class="flex justify-between"><span>Education, Degree, Institution</span><b>20%</b></div>
          <div class="flex justify-between"><span>Location, Availability, Notice</span><b>15%</b></div>
          <div class="flex justify-between"><span>AI Semantic, Fit, Communication</span><b>10%</b></div>
          <div class="divider" style="margin:6px 0;"></div>
          <div class="flex justify-between" style="color:var(--green);font-weight:700;"><span>Total</span><b>100% ✓</b></div>
        </div>
      </div>
      <div class="card card-pad">
        <div class="section-title">Photo Requirement</div>
        <div class="alert alert-amber"><span class="alert-icon">⚠️</span><span>Candidates <b>must upload a reference photo</b> during application. This will be used for face verification during the proctored exam.</span></div>
        <div class="mt-12 text-sm text-slate">Mandatory uploads: <b>Resume</b> (PDF/DOCX) + <b>Reference Photo</b> (JPG/PNG, face clearly visible)</div>
      </div>
    </div>
  </div>
`;

HR.candidates=()=>`
  <div class="page-header">
    <div><h1>Candidates — Senior Business Analyst</h1><div class="sub">4,012 applications · ATS scored and ranked</div></div>
    <div class="flex gap-8"><button class="btn btn-outline">📥 Export CSV</button><button class="btn btn-gold" onclick="showHR('assessmentSetup')">🤖 Generate Assessment →</button></div>
  </div>

  <div class="grid-4 mb-20">
    <div class="card card-pad stripe-green"><div class="val mono" style="font-size:20px;">486</div><div class="lbl">Strong Match (80–100)</div><div class="delta up">Top shortlist</div></div>
    <div class="card card-pad stripe-gold"><div class="val mono" style="font-size:20px;">634</div><div class="lbl">Good Match (60–79)</div></div>
    <div class="card card-pad stripe-amber"><div class="val mono" style="font-size:20px;">1,240</div><div class="lbl">Moderate (40–59)</div></div>
    <div class="card card-pad stripe-red"><div class="val mono" style="font-size:20px;">1,652</div><div class="lbl">Low / No Match (0–39)</div></div>
  </div>

  <div class="filters-bar">
    <input class="search-input" placeholder="Search candidate name, skill, location…"/>
    <span class="chip active">All (4,012)</span>
    <span class="chip">Strong Match (486)</span>
    <span class="chip">Good Match (634)</span>
    <span class="chip">Score ≥ 80</span>
    <span class="chip">Location ▾</span>
    <span class="chip">Experience ▾</span>
  </div>

  <div class="table-wrap">
    <table>
      <thead><tr>
        <th><input type="checkbox" class="checkbox"/></th>
        <th>Candidate</th><th>ATS Score</th><th>Skills</th><th>Experience</th>
        <th>Location</th><th>Certification</th><th>Exp.</th><th>Match</th><th>Status</th><th></th>
      </tr></thead>
      <tbody>
        ${CANDS.map(c=>`<tr>
          <td><input type="checkbox" class="checkbox"/></td>
          <td><div class="name-cell"><div class="mini-avatar">${c.name.split(' ').map(x=>x[0]).join('')}</div>${c.name}</div></td>
          <td class="mono"><b>${c.score}</b>/100</td>
          <td class="mono">${c.skills}%</td>
          <td class="mono">${c.exp}%</td>
          <td>${c.loc}</td>
          <td>${c.cert}</td>
          <td>${c.years}</td>
          <td>${catBadge(c.cat)}</td>
          <td><span class="badge ${c.status==='Invited'?'badge-gold':'badge-indigo'}">${c.status}</span></td>
          <td><button class="btn btn-ghost btn-sm" onclick="showHR('candidateProfile')">View →</button></td>
        </tr>`).join('')}
      </tbody>
    </table>
  </div>
  <div class="flex justify-between mt-12 text-sm text-slate">
    <span>Showing 8 of 4,012 candidates</span>
    <div class="flex gap-8">
      <button class="btn btn-outline btn-sm">← Prev</button>
      <span style="padding:5px 12px;background:#fff;border:1px solid var(--hairline);border-radius:6px;font-size:12px;">1 / 502</span>
      <button class="btn btn-outline btn-sm">Next →</button>
    </div>
  </div>
`;

HR.candidateProfile=()=>`
  <div class="page-header">
    <div><h1>Ananya Reddy</h1><div class="sub">Senior Business Analyst · Applied 3 days ago</div></div>
    <div class="flex gap-8">
      <button class="btn btn-danger-o btn-sm" onclick="alert('Candidate rejected. Email notification sent.')">✗ Reject</button>
      <button class="btn btn-amber btn-sm" onclick="alert('Candidate placed on Hold. Will be reconsidered.')">⏸ Hold</button>
      <button class="btn btn-primary" onclick="showHR('assessmentSetup')">📋 Send Assessment →</button>
      <button class="btn btn-green" onclick="alert('Candidate SELECTED! Final offer email dispatched.')">✓ Select</button>
    </div>
  </div>

  <div class="stepper">
    ${stepEl(1,'Applied','done')}${stepLine()}
    ${stepEl(2,'ATS Screened','done')}${stepLine()}
    ${stepEl(3,'Assessment','active')}${stepLine()}
    ${stepEl(4,'HR Interview','')}${stepLine()}
    ${stepEl(5,'Final Decision','')}
  </div>

  <div class="grid-2">
    <div class="card card-pad">
      <div class="section-title">Profile</div>
      <div class="flex gap-16 mb-16 items-center">
        <div style="width:56px;height:56px;border-radius:50%;background:var(--indigo-light);display:flex;align-items:center;justify-content:center;font-size:20px;font-weight:700;color:var(--indigo);font-family:'Fraunces',serif;">AR</div>
        <div>
          <div style="font-weight:700;font-size:17px;">Ananya Reddy</div>
          <div class="text-sm text-slate">ananya.reddy@email.com · +91 98765 43210</div>
          <div class="text-sm text-slate">Hyderabad, India · CBAP Certified</div>
        </div>
      </div>
      <div class="divider"></div>
      <div class="text-xs text-slate mb-8 font-bold" style="text-transform:uppercase;letter-spacing:.04em;">Matched Skills</div>
      <div class="flex gap-6 mb-16" style="flex-wrap:wrap;">${['SQL ✓','Power BI ✓','Stakeholder Mgmt ✓','JIRA ✓','Requirement Gathering ✓','Python (basic)'].map(t=>`<span class="badge badge-indigo">${t}</span>`).join('')}</div>
      <div class="text-xs text-slate mb-8 font-bold" style="text-transform:uppercase;letter-spacing:.04em;">Experience Timeline</div>
      <div class="text-sm">
        <div style="padding:8px 0;border-bottom:1px solid var(--hairline);"><b>Senior Analyst</b> — Cognizant · 2023–Present</div>
        <div style="padding:8px 0;border-bottom:1px solid var(--hairline);"><b>Business Analyst</b> — TCS · 2020–2023</div>
        <div style="padding:8px 0;"><b>Associate Analyst</b> — Infosys · 2019–2020</div>
      </div>
      <div class="divider"></div>
      <div class="alert alert-green"><span class="alert-icon">✅</span><span>Reference photo uploaded and stored. Face verification will run during proctored exam.</span></div>
    </div>

    <div>
      <div class="card card-pad mb-16" style="text-align:center;">
        <div class="section-title" style="justify-content:center;">ATS Score</div>
        ${ring(91,180,'var(--gold)',true,'/ 100')}
        <div class="mt-12">${catBadge('Strong')}</div>
        <div class="divider"></div>
        <div style="text-align:left;">
          ${scoreRow('Skills Match','28','30')}
          ${scoreRow('Experience','22','25')}
          ${scoreRow('Education','18','20')}
          ${scoreRow('Location','13','15')}
          ${scoreRow('AI Semantic Match','10','10')}
        </div>
      </div>
      <div class="card card-pad">
        <div class="section-title">Score Explainability</div>
        <div class="grid-2-eq">
          <div>${radar(['Skills','Experience','Edu.','Location','Semantic'],[93,85,90,70,100],'#333D79')}</div>
          <div class="text-sm text-slate" style="font-size:12.3px;">
            <p><b style="color:var(--ink);">Strengths:</b> Strong keyword overlap on SQL, Power BI, stakeholder management. CBAP certification directly matches preferred credential.</p>
            <p class="mt-12"><b style="color:var(--ink);">Gaps:</b> Location is partial match — interest in remote flagged. Experience at 5.2 years comfortably in 4–7 band.</p>
          </div>
        </div>
      </div>
    </div>
  </div>
`;

HR.assessmentSetup=()=>`
  <div class="page-header">
    <div><h1>AI Assessment Generator</h1><div class="sub">Auto-generate role-specific questions from the JD competencies · HR review before dispatch</div></div>
    <div class="flex gap-8"><button class="btn btn-outline">Regenerate All</button><button class="btn btn-primary" onclick="showHR('invitations')">Approve & Send Invitations →</button></div>
  </div>

  <div class="grid-2">
    <div>
      <div class="card card-pad mb-16">
        <div class="section-title">Assessment Configuration</div>
        <div class="form-grid">
          <div class="field"><label>Duration</label><select><option>60 minutes</option><option>90 minutes</option><option>120 minutes</option></select></div>
          <div class="field"><label>Total Questions</label><select><option>20 Questions</option><option>30 Questions</option><option>40 Questions</option></select></div>
          <div class="field"><label>Passing Score</label><input value="70 / 100"/></div>
          <div class="field"><label>Difficulty</label><select><option>Adaptive</option><option>Easy</option><option>Medium</option><option>Hard</option></select></div>
        </div>
        <div class="alert alert-indigo"><span class="alert-icon">🤖</span><span>AI has generated 20 questions based on the JD. Technical (10), Behavioral (6), Situational (4).</span></div>
      </div>
      <div class="card card-pad">
        <div class="section-title">Proctoring Settings</div>
        <div class="check-row"><span class="text-sm">📷 Webcam monitoring (required)</span><span class="badge badge-green">ON</span></div>
        <div class="check-row"><span class="text-sm">🖥️ Screen lockdown (tab switch detection)</span><span class="badge badge-green">ON</span></div>
        <div class="check-row"><span class="text-sm">👤 Face verification every 5 mins</span><span class="badge badge-green">ON</span></div>
        <div class="check-row"><span class="text-sm">🎙️ Audio environment monitoring</span><span class="badge badge-amber">Optional</span></div>
        <div class="check-row"><span class="text-sm">❓ Question randomization</span><span class="badge badge-green">ON</span></div>
      </div>
    </div>

    <div>
      <div class="section-title" style="margin-bottom:10px;">AI Generated Questions <span class="hint">Click to edit any question</span></div>
      ${[
        ['Technical','SQL','You have two tables: Orders (order_id, customer_id, total) and Customers (customer_id, name, city). Write a query to find the top 5 customers by total order value.'],
        ['Technical','Power BI','Explain the difference between calculated columns and measures in Power BI. When would you use each?'],
        ['Behavioral','Stakeholder Mgmt','Describe a situation where you had to manage conflicting requirements from multiple stakeholders. How did you resolve it?'],
        ['Situational','Problem Solving','A key project stakeholder suddenly changes requirements 2 weeks before the deadline. Walk us through how you would handle this.'],
        ['Technical','Requirements','What are the key components of a well-written Business Requirements Document (BRD)? Give an example.'],
      ].map(([type,topic,q],i)=>`
        <div class="q-card">
          <div class="q-card-header">
            <div class="flex items-center gap-8"><div class="q-num">${i+1}</div><span class="badge ${type==='Technical'?'badge-indigo':type==='Behavioral'?'badge-green':'badge-amber'}">${type}</span><span class="badge badge-gray">${topic}</span></div>
            <div class="flex gap-6"><button class="btn btn-ghost btn-sm">✎ Edit</button><button class="btn btn-ghost btn-sm" style="color:var(--red);">✕</button></div>
          </div>
          <p style="font-size:13px;color:var(--ink);line-height:1.6;">${q}</p>
        </div>
      `).join('')}
      <button class="btn btn-outline w-full" style="justify-content:center;">+ Add Custom Question</button>
    </div>
  </div>
`;

HR.invitations=()=>`
  <div class="page-header">
    <div><h1>Send Assessment Invitations</h1><div class="sub">Select candidates and dispatch Email + WhatsApp notifications with secure exam links</div></div>
    <div class="flex gap-8">
      <button class="btn btn-outline">Preview Email Template</button>
      <button class="btn btn-primary" onclick="alert('Invitations sent! Email + WhatsApp dispatched to 50 candidates.')">📤 Send to Selected (50)</button>
    </div>
  </div>

  <div class="grid-2-eq mb-20">
    <div class="card card-pad stripe-indigo">
      <div class="section-title">Email Template Preview</div>
      <div style="background:var(--paper);border-radius:8px;padding:16px;font-size:12.5px;line-height:1.8;">
        <b>Subject:</b> Your Assessment for Senior Business Analyst — SYS AI<br><br>
        Dear <b>[Candidate Name]</b>,<br><br>
        Congratulations! You have been shortlisted for the <b>Senior Business Analyst</b> role.<br><br>
        📋 <b>Assessment Details:</b><br>
        · Duration: 60 minutes<br>
        · Questions: 20<br>
        · Passing Score: 70/100<br>
        · Deadline: 72 hours from now<br><br>
        🔗 <b>Secure Exam Link:</b> <span style="color:var(--indigo);">https://sysai.app/exam/[TOKEN]</span><br><br>
        Note: Webcam and screen monitoring will be active during the exam.<br><br>
        Best regards,<br>SYS AI Recruitment Team
      </div>
    </div>
    <div class="card card-pad stripe-green">
      <div class="section-title">WhatsApp Message Preview</div>
      <div style="background:#ECF8ED;border-radius:8px;padding:16px;font-size:12.5px;line-height:1.8;border-left:4px solid var(--green);">
        🎉 Hi <b>[Name]</b>, you're shortlisted for <b>Senior Business Analyst</b> at our company!<br><br>
        📋 Complete your 60-min online assessment:<br>
        👉 https://sysai.app/exam/[TOKEN]<br><br>
        ⏰ Valid for 72 hours<br>
        📷 Webcam required<br><br>
        Reach us at hr@company.com for any questions.<br>
        — SYS AI Team
      </div>
      <div class="alert alert-green mt-12"><span class="alert-icon">✅</span><span>WhatsApp messages are sent via API. Delivery receipts tracked in real-time.</span></div>
    </div>
  </div>

  <div class="card card-pad">
    <div class="section-title">Candidates to Invite (Top 50 — Strong Match)</div>
    <div class="table-wrap" style="border:none;">
      <table>
        <thead><tr><th><input type="checkbox" class="checkbox" checked/></th><th>Candidate</th><th>ATS Score</th><th>Email</th><th>Phone</th><th>Invitation Status</th></tr></thead>
        <tbody>
          ${CANDS.filter(c=>c.score>=69).map(c=>`<tr>
            <td><input type="checkbox" class="checkbox" checked/></td>
            <td><div class="name-cell"><div class="mini-avatar">${c.name.split(' ').map(x=>x[0]).join('')}</div>${c.name}</div></td>
            <td class="mono"><b>${c.score}</b></td>
            <td class="text-sm text-slate">${c.name.toLowerCase().replace(' ','.')}@email.com</td>
            <td class="text-sm text-slate">+91 9876XXXXXX</td>
            <td><span class="badge ${c.status==='Invited'?'badge-gold':'badge-gray'}">${c.status==='Invited'?'✓ Sent':'Pending'}</span></td>
          </tr>`).join('')}
        </tbody>
      </table>
    </div>
  </div>
`;

HR.liveMonitoring=()=>`
  <div class="page-header">
    <div><h1>Live Exam Monitoring</h1><div class="sub">Real-time oversight of active assessment sessions · 3 alerts require attention</div></div>
    <div class="flex gap-8"><span class="badge badge-red" style="padding:8px 14px;font-size:12px;">● 3 Active Sessions</span><button class="btn btn-outline">📥 Export Log</button></div>
  </div>

  <div class="grid-4 mb-20">
    <div class="card card-pad stripe-green"><div class="val mono" style="font-size:20px;">3</div><div class="lbl">Currently Active</div></div>
    <div class="card card-pad stripe-amber"><div class="val mono" style="font-size:20px;">2</div><div class="lbl">Warnings Issued</div></div>
    <div class="card card-pad stripe-red"><div class="val mono" style="font-size:20px;">1</div><div class="lbl">High Severity Flag</div></div>
    <div class="card card-pad stripe-indigo"><div class="val mono" style="font-size:20px;">34</div><div class="lbl">Exams Completed Today</div></div>
  </div>

  <div class="grid-3">
    ${[
      {name:'Ananya Reddy',progress:65,time:'38:22 left',flags:0,face:'✅ Verified',status:'green'},
      {name:'Rahul Kumar',progress:40,time:'51:10 left',flags:2,face:'⚠️ Re-verify',status:'amber'},
      {name:'Divya Menon',progress:80,time:'14:55 left',flags:1,face:'⚠️ Low confidence',status:'amber'},
    ].map(s=>`
      <div class="card card-pad ${s.status==='red'?'stripe-red':s.status==='amber'?'stripe-amber':'stripe-green'}">
        <div class="flex justify-between items-center mb-12">
          <div class="flex items-center gap-8"><div class="mini-avatar">${s.name.split(' ').map(x=>x[0]).join('')}</div><b>${s.name}</b></div>
          <span class="badge ${s.flags===0?'badge-green':s.flags===1?'badge-amber':'badge-red'}">${s.flags} flags</span>
        </div>
        <div class="cam-box mb-12" style="height:120px;font-size:11px;color:#666;">📷 Live Webcam Feed<br><span style="font-size:10px;margin-top:4px;display:block;">Click to expand</span></div>
        <div class="text-sm mb-8"><div class="flex justify-between mb-6"><span style="color:var(--slate);">Progress</span><b>${s.progress}%</b></div><div class="progress-track"><div class="progress-fill" style="width:${s.progress}%;"></div></div></div>
        <div class="flex justify-between text-sm mt-8"><span class="text-slate">Time Remaining</span><b class="mono">${s.time}</b></div>
        <div class="flex justify-between text-sm mt-6"><span class="text-slate">Face Status</span><span>${s.face}</span></div>
        <div class="flex gap-6 mt-12">
          <button class="btn btn-outline btn-sm" style="flex:1;justify-content:center;" onclick="alert('Warning message sent to ${s.name}')">⚠️ Warn</button>
          <button class="btn btn-danger btn-sm" style="flex:1;justify-content:center;" onclick="alert('Session terminated for ${s.name}. Recorded as proctoring violation.')">■ Terminate</button>
        </div>
      </div>
    `).join('')}
  </div>

  <div class="card card-pad mt-20">
    <div class="section-title">Recent Proctoring Events</div>
    <div class="table-wrap" style="border:none;">
      <table>
        <thead><tr><th>Time</th><th>Candidate</th><th>Event</th><th>Severity</th><th>Action</th></tr></thead>
        <tbody>
          ${[
            ['14:32:05','Rahul Kumar','Tab Switch Detected','HIGH'],
            ['14:28:41','Rahul Kumar','Face Not Detected (4s)','MEDIUM'],
            ['14:25:18','Divya Menon','Multiple faces in frame','MEDIUM'],
            ['14:20:03','Ananya Reddy','Tab Switch Detected','LOW'],
            ['14:15:55','Rahul Kumar','Background noise spike','LOW'],
          ].map(([t,n,e,sev])=>`<tr>
            <td class="mono text-xs">${t}</td>
            <td><div class="name-cell"><div class="mini-avatar">${n.split(' ').map(x=>x[0]).join('')}</div>${n}</div></td>
            <td class="text-sm">${e}</td>
            <td><span class="badge ${sev==='HIGH'?'badge-red':sev==='MEDIUM'?'badge-amber':'badge-gold'}">${sev}</span></td>
            <td><button class="btn btn-ghost btn-sm">Review →</button></td>
          </tr>`).join('')}
        </tbody>
      </table>
    </div>
  </div>
`;

HR.proctoringReview=()=>`
  <div class="page-header">
    <div><h1>Proctoring Review</h1><div class="sub">Detailed proctoring analysis for completed exam sessions</div></div>
    <div class="flex gap-8"><button class="btn btn-outline">📥 Export Report</button></div>
  </div>

  <div class="grid-2">
    <div class="card card-pad">
      <div class="section-title">Rahul Kumar — Proctoring Summary</div>
      <div class="grid-2-eq mb-16">
        <div class="stat-box"><div class="n" style="color:var(--red);">2</div><div class="l">High Severity</div></div>
        <div class="stat-box"><div class="n" style="color:var(--amber);">3</div><div class="l">Medium Severity</div></div>
      </div>
      <div class="alert alert-red"><span class="alert-icon">🚨</span><span><b>Recommendation:</b> Multiple high-severity violations detected. HR review required before proceeding to final decision.</span></div>
      <div class="divider"></div>
      <div class="section-title" style="font-size:13px;">Face Verification Log</div>
      ${[['14:05','✅ MATCH','98.2% confidence'],['14:10','✅ MATCH','96.8% confidence'],['14:15','⚠️ NO FACE','Camera obstructed'],['14:20','✅ MATCH','91.4% confidence'],['14:25','❌ MISMATCH','Different person detected']].map(([t,r,c])=>`<div class="check-row"><span class="mono text-xs" style="color:var(--slate);">${t}</span><span class="text-sm">${r}</span><span class="text-xs text-slate">${c}</span></div>`).join('')}
    </div>
    <div class="card card-pad">
      <div class="section-title">Identity Comparison</div>
      <div class="grid-2-eq mb-12">
        <div><div class="text-xs text-slate mb-6" style="text-align:center;">Application Photo</div><div style="background:var(--paper);border:1px solid var(--hairline);border-radius:8px;height:140px;display:flex;align-items:center;justify-content:center;font-size:30px;">👤</div></div>
        <div><div class="text-xs text-slate mb-6" style="text-align:center;">Last Webcam Frame</div><div style="background:var(--paper);border:1px solid var(--hairline);border-radius:8px;height:140px;display:flex;align-items:center;justify-content:center;font-size:30px;">👥</div></div>
      </div>
      <div class="alert alert-red"><span class="alert-icon">❌</span><span>Last face check showed <b>possible impersonation</b>. Confidence: 34%. HR must decide whether to disqualify.</span></div>
      <div class="divider"></div>
      <div class="section-title" style="font-size:13px;">Flag Timeline</div>
      ${[['Tab Switch','14:32','HIGH'],['Face Missing','14:28','MEDIUM'],['No Face','14:15','HIGH'],['Noise','14:10','LOW']].map(([e,t,s])=>`<div class="check-row"><span class="text-sm">${e}</span><span class="mono text-xs text-slate">${t}</span><span class="badge ${s==='HIGH'?'badge-red':s==='MEDIUM'?'badge-amber':'badge-gold'}">${s}</span></div>`).join('')}
    </div>
  </div>
`;

HR.finalReview=()=>`
  <div class="page-header">
    <div><h1>Final Weighted Scores</h1><div class="sub">Combined ATS + Assessment + Proctoring scores · ranked for HR decision</div></div>
    <div class="flex gap-8"><button class="btn btn-outline">📥 Export Report</button><button class="btn btn-primary" onclick="showHR('decisions')">Proceed to Decisions →</button></div>
  </div>

  <div class="alert alert-indigo mb-20"><span class="alert-icon">ℹ️</span><span><b>Scoring Formula:</b> Final Score = (ATS × 20%) + (Assessment × 50%) + (Interview × 30%) — configurable per job. Proctoring flags are shown as risk indicators.</span></div>

  <div class="table-wrap">
    <table>
      <thead><tr>
        <th>#</th><th>Candidate</th><th>ATS Score</th><th>Assessment</th><th>Final Score</th><th>Proctoring Risk</th><th>AI Recommendation</th><th></th>
      </tr></thead>
      <tbody>
        ${[
          {name:'Ananya Reddy',ats:91,assess:87,final:84,risk:'Low','rec':'Hire'},
          {name:'Divya Menon',ats:85,assess:82,final:79,risk:'Low','rec':'Hire'},
          {name:'Farah Khan',ats:88,assess:75,final:80,risk:'Low','rec':'Hire'},
          {name:'Rahul Kumar',ats:82,assess:70,final:76,risk:'High','rec':'Review'},
          {name:'Meera Iyer',ats:76,assess:68,final:70,risk:'Low','rec':'Hold'},
          {name:'Sana Sheikh',ats:69,assess:60,final:64,risk:'Medium','rec':'Hold'},
        ].map((c,i)=>`<tr>
          <td class="mono text-slate">${i+1}</td>
          <td><div class="name-cell"><div class="mini-avatar">${c.name.split(' ').map(x=>x[0]).join('')}</div>${c.name}</div></td>
          <td class="mono"><b>${c.ats}</b>/100</td>
          <td class="mono"><b>${c.assess}</b>/100</td>
          <td><div class="flex items-center gap-8">${ring(c.final,44,'var(--gold)',false,'')}<b class="mono" style="font-size:16px;">${c.final}</b></div></td>
          <td><span class="badge ${c.risk==='Low'?'badge-green':c.risk==='Medium'?'badge-amber':'badge-red'}">${c.risk} Risk</span></td>
          <td><span class="badge ${c.rec==='Hire'?'badge-green':c.rec==='Hold'?'badge-gold':'badge-amber'}">${c.rec}</span></td>
          <td><button class="btn btn-ghost btn-sm" onclick="showHR('candidateProfile')">View →</button></td>
        </tr>`).join('')}
      </tbody>
    </table>
  </div>
`;

HR.hrInterview=()=>`
  <div class="page-header">
    <div><h1>Manual HR Interviews</h1><div class="sub">Schedule in-person or virtual interviews for shortlisted candidates</div></div>
    <div class="flex gap-8"><button class="btn btn-outline">📅 Sync Calendar</button><button class="btn btn-primary" onclick="alert('Interview scheduled! Google Meet link + Email + WhatsApp sent to candidate.')">+ Schedule Interview</button></div>
  </div>

  <div class="grid-2-eq mb-20">
    <div class="card card-pad">
      <div class="section-title">Schedule New Interview</div>
      <div class="field"><label>Candidate</label><select><option>Ananya Reddy (Score: 84)</option><option>Divya Menon (Score: 79)</option><option>Farah Khan (Score: 80)</option></select></div>
      <div class="field"><label>Interviewer</label><select><option>Priya Nair (HR Manager)</option><option>Aarav Singh (Tech Lead)</option><option>Raj Kumar (Hiring Manager)</option></select></div>
      <div class="form-grid">
        <div class="field"><label>Date</label><input type="date"/></div>
        <div class="field"><label>Time</label><input type="time" value="10:00"/></div>
      </div>
      <div class="field"><label>Mode</label><select><option>Google Meet (Virtual)</option><option>In-Person — Office</option><option>Phone Call</option></select></div>
      <div class="field"><label>Notes for Interviewer</label><textarea placeholder="Focus areas, specific questions to probe…"></textarea></div>
      <button class="btn btn-primary w-full" style="justify-content:center;margin-top:8px;" onclick="alert('Interview scheduled! Notifications sent via Email and WhatsApp.')">📤 Schedule & Notify Candidate</button>
    </div>
    <div>
      <div class="card card-pad mb-16">
        <div class="section-title">Upcoming Interviews</div>
        ${[
          {name:'Ananya Reddy',time:'Today, 3:00 PM',mode:'Google Meet',interviewer:'Priya Nair'},
          {name:'Divya Menon',time:'Tomorrow, 11:00 AM',mode:'In-Person',interviewer:'Raj Kumar'},
          {name:'Farah Khan',time:'Sep 19, 2:30 PM',mode:'Google Meet',interviewer:'Aarav Singh'},
        ].map(i=>`
          <div class="interview-card">
            <div class="mini-avatar" style="width:36px;height:36px;font-size:13px;">${i.name.split(' ').map(x=>x[0]).join('')}</div>
            <div style="flex:1;">
              <div style="font-weight:600;font-size:13px;">${i.name}</div>
              <div class="text-xs text-slate mt-6">📅 ${i.time} · ${i.mode}</div>
              <div class="text-xs text-slate">👤 ${i.interviewer}</div>
            </div>
            <div class="flex gap-6">
              <button class="btn btn-outline btn-sm" onclick="alert('Joining meeting link for ${i.name}')">Join</button>
              <button class="btn btn-ghost btn-sm">Cancel</button>
            </div>
          </div>
        `).join('')}
      </div>
      <div class="card card-pad">
        <div class="section-title">Notification Preview</div>
        <div class="alert alert-green"><span class="alert-icon">✅</span><span>Candidate receives <b>Email + WhatsApp</b> with: meeting link, date/time, interviewer name, and preparation tips.</span></div>
        <div class="alert alert-indigo mt-8"><span class="alert-icon">📧</span><span>HR receives calendar invite automatically synced with the candidate's selected slot.</span></div>
      </div>
    </div>
  </div>
`;

HR.decisions=()=>`
  <div class="page-header">
    <div><h1>Final HR Decisions</h1><div class="sub">Select, Hold, or Reject candidates — decisions trigger automatic notifications</div></div>
    <div class="flex gap-8"><button class="btn btn-outline">📥 Download Report</button></div>
  </div>

  <div class="alert alert-amber mb-20"><span class="alert-icon">⚠️</span><span><b>Philosophy:</b> "AI understands, Software calculates and controls, <b>HR decides.</b>" All final decisions are made by your team. AI only recommends.</span></div>

  ${[
    {name:'Ananya Reddy',score:84,rec:'Hire',ats:91,assess:87,risk:'Low',status:null},
    {name:'Divya Menon',score:79,rec:'Hire',ats:85,assess:82,risk:'Low',status:null},
    {name:'Farah Khan',score:80,rec:'Hire',ats:88,assess:75,risk:'Low',status:null},
    {name:'Rahul Kumar',score:76,rec:'Review',ats:82,assess:70,risk:'High',status:null},
    {name:'Meera Iyer',score:70,rec:'Hold',ats:76,assess:68,risk:'Low',status:null},
    {name:'Sana Sheikh',score:64,rec:'Hold',ats:69,assess:60,risk:'Medium',status:null},
  ].map((c,i)=>`
    <div class="card card-pad mb-12" id="dec_${i}">
      <div class="flex items-center gap-16">
        <div class="mini-avatar" style="width:40px;height:40px;font-size:14px;">${c.name.split(' ').map(x=>x[0]).join('')}</div>
        <div style="flex:1;">
          <div style="font-weight:700;font-size:14px;">${c.name}</div>
          <div class="flex gap-8 mt-6 items-center">
            <span class="text-xs text-slate">ATS: <b>${c.ats}</b></span>
            <span class="text-xs text-slate">Assessment: <b>${c.assess}</b></span>
            <span class="text-xs text-slate">Final: <b class="mono" style="color:var(--gold);">${c.score}</b></span>
            <span class="badge ${c.risk==='Low'?'badge-green':c.risk==='Medium'?'badge-amber':'badge-red'}">${c.risk} Risk</span>
            <span class="badge ${c.rec==='Hire'?'badge-green':c.rec==='Hold'?'badge-gold':'badge-amber'}">AI: ${c.rec}</span>
          </div>
        </div>
        <div class="flex gap-8">
          <button class="btn btn-danger-o btn-sm" onclick="makeDecision(${i},'reject','${c.name}')">✗ Reject</button>
          <button class="btn btn-amber btn-sm" onclick="makeDecision(${i},'hold','${c.name}')">⏸ Hold</button>
          <button class="btn btn-green btn-sm" onclick="makeDecision(${i},'select','${c.name}')">✓ Select</button>
        </div>
      </div>
    </div>
  `).join('')}
`;

function makeDecision(i,action,name){ alert("Decision made for " + name); }

HR.analytics=()=>`
  <div class="page-header"><div><h1>Recruitment Analytics</h1><div class="sub">Data-driven insights across your hiring pipeline</div></div></div>

  <div class="grid-3 mb-20">
    <div class="card card-pad">
      <div class="section-title">Candidates by Category</div>
      ${hbar('Strong Match','486',100,'var(--green)')}${hbar('Good Match','634',78,'var(--gold)')}${hbar('Moderate','1,240',65,'var(--amber)')}${hbar('Low Match','1,652',55,'var(--red)')}
    </div>
    <div class="card card-pad">
      <div class="section-title">ATS Score Distribution</div>
      <div class="vbars">${vbar('0–20','12',6)}${vbar('21–40','58',22)}${vbar('41–60','410',55)}${vbar('61–80','1,240',85)}${vbar('81–100','486',100)}</div>
    </div>
    <div class="card card-pad">
      <div class="section-title">Top Skills in Pool</div>
      ${hbar('SQL','2,410',100)}${hbar('Python','1,890',78)}${hbar('Power BI','1,120',46)}${hbar('Stakeholder Mgmt','980',41)}${hbar('Agile/JIRA','870',36)}
    </div>
  </div>

  <div class="grid-2-eq mb-20">
    <div class="card card-pad">
      <div class="section-title">Hiring Funnel Efficiency</div>
      ${[['Applied → Screened',85,'var(--indigo)'],['Screened → Shortlisted',14,'var(--gold)'],['Shortlisted → Assessment',4.5,'var(--amber)'],['Assessment → HR Interview',74,'var(--green)'],['Interview → Offer',38,'var(--green)']].map(([s,p,c])=>`<div class="mb-12"><div class="flex justify-between text-sm mb-6"><span>${s}</span><b class="mono">${p}%</b></div><div class="progress-track"><div class="progress-fill" style="width:${p}%;background:${c};"></div></div></div>`).join('')}
    </div>
    <div class="card card-pad">
      <div class="section-title">Time to Hire Metrics</div>
      ${[['JD Creation → Screening','1 day'],['Screening Complete','2.5 hours (AI-powered)'],['Shortlist → Assessment','2 days'],['Assessment Window','72 hours'],['Assessment → Decision','3 days'],['Total (avg)','8.5 days']].map(([s,t])=>`<div class="check-row"><span class="text-sm">${s}</span><b class="mono" style="color:var(--indigo);">${t}</b></div>`).join('')}
    </div>
  </div>
`;

HR.settings=()=>`
  <div class="page-header"><div><h1>Platform Settings</h1><div class="sub">Configure notifications, integrations, and system preferences</div></div><div class="flex gap-8"><button class="btn btn-primary" onclick="alert('Settings saved!')">Save Changes</button></div></div>

  <div class="grid-2-eq">
    <div>
      <div class="card card-pad mb-16">
        <div class="section-title">Notification Settings</div>
        ${[['Email Notifications (Candidates)','Send assessment invites, decisions via email','ON'],['WhatsApp Notifications','Send WhatsApp messages to candidates','ON'],['HR Alerts','Alert HR on proctoring violations','ON'],['Weekly Report Email','Auto-send pipeline summary every Monday','OFF']].map(([t,d,s])=>`<div class="check-row"><div><div style="font-weight:600;font-size:13px;">${t}</div><div class="text-xs text-slate mt-4">${d}</div></div><span class="badge ${s==='ON'?'badge-green':'badge-gray'}" style="cursor:pointer;" onclick="this.textContent=this.textContent==='ON'?'OFF':'ON';this.className='badge '+(this.textContent==='ON'?'badge-green':'badge-gray');">${s}</span></div>`).join('')}
      </div>
      <div class="card card-pad">
        <div class="section-title">AI Model Settings</div>
        <div class="field"><label>AI Provider</label><select><option>AWS Bedrock (Claude 3)</option><option>OpenAI GPT-4</option><option>Google Gemini</option></select></div>
        <div class="field"><label>ATS Score Threshold (Strong Match)</label><input value="80" type="number"/></div>
        <div class="field"><label>Max Questions per Assessment</label><input value="20" type="number"/></div>
      </div>
    </div>
    <div>
      <div class="card card-pad mb-16">
        <div class="section-title">Proctoring Settings</div>
        <div class="field"><label>Face Verification Interval</label><select><option>Every 5 minutes</option><option>Every 10 minutes</option><option>Continuous</option></select></div>
        <div class="field"><label>Max Tab Switch Warnings</label><input value="3" type="number"/></div>
        <div class="field"><label>Face Match Confidence Threshold</label><input value="85%" /></div>
      </div>
      <div class="card card-pad">
        <div class="section-title">Integrations</div>
        ${[['📧 AWS SES (Email)','Connected','green'],['💬 WhatsApp Business API','Connected','green'],['☁️ AWS S3 (Storage)','Connected','green'],['📹 AWS Rekognition (Face)','Configured (Mock)','amber'],['📅 Google Calendar','Not connected','gray']].map(([n,s,c])=>`<div class="check-row"><span class="text-sm">${n}</span><span class="badge badge-${c}">${s}</span></div>`).join('')}
      </div>
    </div>
  </div>
`;

/* ===== CANDIDATE SCREENS ===== */
const CAND={};
function candStep(id){ if((window as any).candStep) (window as any).candStep(id); }

CAND.apply=()=>`
  <div class="cand-shell">
    <div class="cand-card">
      <div class="cand-logo"><span style="font-family:'Inter',sans-serif;font-size:20px;font-weight:800;color:var(--sys-navy);letter-spacing:-0.3px;">SYS<span style="color:var(--sys-cyan);">INTELLI</span> AI</span></div>
      <h2 style="font-size:22px;text-align:center;margin-bottom:6px;">Apply for Senior Business Analyst</h2>
      <p style="color:var(--slate);font-size:13px;text-align:center;margin-bottom:24px;">Hyderabad, India · Full-time · 4–7 yrs</p>

      <div class="stepper" style="justify-content:center;">
        ${stepEl(1,'Personal Info','active')}${stepLine()}${stepEl(2,'Upload Documents','')}${stepLine()}${stepEl(3,'Review & Submit','')}
      </div>

      <div class="form-grid" style="margin-top:20px;">
        <div class="field"><label>First Name *</label><input placeholder="Ananya"/></div>
        <div class="field"><label>Last Name *</label><input placeholder="Reddy"/></div>
        <div class="field"><label>Email Address *</label><input type="email" placeholder="ananya@email.com"/></div>
        <div class="field"><label>Phone Number *</label><input placeholder="+91 98765 43210"/></div>
        <div class="field"><label>Current Location *</label><input placeholder="Hyderabad, India"/></div>
        <div class="field"><label>Total Experience</label><input placeholder="5 years 2 months"/></div>
      </div>

      <div class="field mt-12">
        <label>Resume * <span style="font-weight:400;color:var(--slate);">(PDF, DOCX — max 10MB)</span></label>
        <div style="border:2px dashed var(--hairline-strong);border-radius:8px;padding:24px;text-align:center;background:var(--paper);cursor:pointer;" onclick="alert('File picker opened! Select your resume PDF.')">
          <div style="font-size:28px;margin-bottom:8px;">📄</div>
          <div style="font-size:13px;font-weight:600;">Drop resume here or click to browse</div>
          <div class="text-xs text-slate mt-6">AI will automatically parse your resume for ATS scoring</div>
        </div>
      </div>

      <div class="field mt-12">
        <label>Reference Photo * <span style="font-weight:400;color:var(--slate);">(JPG, PNG — face clearly visible)</span></label>
        <div style="border:2px dashed var(--amber);border-radius:8px;padding:20px;text-align:center;background:var(--amber-light);cursor:pointer;" onclick="alert('Photo upload! This photo will be used for identity verification during the proctored exam.')">
          <div style="font-size:28px;margin-bottom:8px;">📷</div>
          <div style="font-size:13px;font-weight:600;color:var(--amber);">Required: Upload Your Photograph</div>
          <div class="text-xs text-slate mt-6">Used for face verification during the proctored assessment. Must match your live webcam.</div>
        </div>
      </div>

      <div class="alert alert-indigo mt-12"><span class="alert-icon">🔒</span><span>By uploading, you consent to biometric face verification during the online assessment. Your data is encrypted and stored securely.</span></div>

      <button class="btn btn-primary w-full mt-16" style="justify-content:center;padding:12px;" onclick="candStep('invitation')">Submit Application →</button>
    </div>
  </div>
`;

CAND.invitation=()=>`
  <div class="cand-shell">
    <div class="cand-card">
      <div class="cand-logo"><span style="font-family:'Inter',sans-serif;font-size:20px;font-weight:800;color:var(--sys-navy);letter-spacing:-0.3px;">SYS<span style="color:var(--sys-cyan);">INTELLI</span> AI</span></div>

      <div class="alert alert-green mb-20"><span class="alert-icon">🎉</span><span><b>Congratulations, Ananya!</b> You've been shortlisted for the Senior Business Analyst role.</span></div>

      <h2 style="font-size:20px;margin-bottom:6px;">Assessment Invitation</h2>
      <p style="color:var(--slate);font-size:13px;margin-bottom:20px;">You have been selected based on your ATS score of 91/100. Please complete the online assessment.</p>

      <div class="card card-pad mb-16" style="background:var(--indigo-light);border-color:var(--indigo);">
        <div class="section-title" style="color:var(--indigo);">📋 Assessment Details</div>
        ${[['Duration','60 Minutes'],['Questions','20 (Technical + Behavioral)'],['Passing Score','70 / 100'],['Deadline','72 hours from now'],['Proctoring','Webcam + Screen monitoring active']].map(([k,v])=>`<div class="check-row"><span class="text-sm" style="color:var(--indigo);">${k}</span><b style="font-size:13px;">${v}</b></div>`).join('')}
      </div>

      <div class="alert alert-amber"><span class="alert-icon">⚠️</span><span><b>Important:</b> Ensure your webcam is working. Your face will be verified against your application photo at regular intervals.</span></div>

      <button class="btn btn-primary w-full mt-16" style="justify-content:center;padding:12px;" onclick="candStep('deviceCheck')">Begin Assessment Setup →</button>
      <button class="btn btn-ghost w-full mt-8" style="justify-content:center;" onclick="alert('Reschedule request sent to HR.')">Request Reschedule</button>
    </div>
  </div>
`;

CAND.deviceCheck=()=>`
  <div class="cand-shell">
    <div class="cand-card">
      <h2 style="font-size:20px;text-align:center;margin-bottom:6px;">Device & System Check</h2>
      <p style="color:var(--slate);font-size:13px;text-align:center;margin-bottom:24px;">Ensure everything is working before you begin</p>

      ${[
        ['Webcam','Working','green','📷'],
        ['Microphone','Working','green','🎙️'],
        ['Screen Share','Ready','green','🖥️'],
        ['Browser','Chrome 128+ ✓','green','🌐'],
        ['Internet Speed','48 Mbps — Good','green','📶'],
        ['Display & Full Screen Mode','Compatible (1920x1080 Full HD) ✓','green','🖥️'],
      ].map(([n,s,c,icon])=>`
        <div class="check-row">
          <div class="flex items-center gap-8"><span style="font-size:18px;">${icon}</span><div><div style="font-weight:600;font-size:13px;">${n}</div><div class="text-xs text-slate mt-4">${s}</div></div></div>
          <span class="badge badge-${c}">${c==='green'?'✓ OK':'⚠️ Check'}</span>
        </div>
      `).join('')}

      <div class="alert alert-green mt-16"><span class="alert-icon">✅</span><span>All systems are ready. Proceed to consent and then start your exam.</span></div>
      <button class="btn btn-primary w-full mt-16" style="justify-content:center;padding:12px;" onclick="candStep('consent')">All Good — Continue →</button>
    </div>
  </div>
`;

CAND.consent=()=>`
  <div class="cand-shell">
    <div class="cand-card">
      <h2 style="font-size:20px;text-align:center;margin-bottom:6px;">Consent & Agreement</h2>
      <p style="color:var(--slate);font-size:13px;text-align:center;margin-bottom:24px;">Please read and agree to proceed with the proctored exam</p>

      <div style="background:var(--paper);border:1px solid var(--hairline);border-radius:8px;padding:16px;max-height:220px;overflow-y:auto;font-size:12.5px;line-height:1.8;margin-bottom:16px;">
        <b>Proctoring Consent & Terms</b><br><br>
        By proceeding, you consent to:<br>
        1. <b>Webcam Recording:</b> Your video will be monitored and recorded throughout the exam.<br>
        2. <b>Screen Capture:</b> Your screen activity will be tracked. Tab switching is not permitted.<br>
        3. <b>Face Verification:</b> Your face will be compared to your application photo at 5-minute intervals.<br>
        4. <b>Data Storage:</b> All proctoring data is securely stored for 90 days for HR review.<br>
        5. <b>Violation Policy:</b> Multiple violations may lead to disqualification from the recruitment process.<br>
        6. <b>Exam Integrity:</b> Any attempt to use external resources, communicate with others, or have someone else take the exam will result in immediate disqualification.<br><br>
        Your data will not be shared with third parties and will be deleted after the recruitment cycle closes.
      </div>

      <label style="display:flex;align-items:flex-start;gap:10px;font-size:13px;cursor:pointer;margin-bottom:10px;">
        <input type="checkbox" style="margin-top:3px;accent-color:var(--indigo);width:16px;height:16px;" id="consent1"/>
        <span>I consent to webcam monitoring and face verification during this exam</span>
      </label>
      <label style="display:flex;align-items:flex-start;gap:10px;font-size:13px;cursor:pointer;margin-bottom:20px;">
        <input type="checkbox" style="margin-top:3px;accent-color:var(--indigo);width:16px;height:16px;" id="consent2"/>
        <span>I agree to the exam rules and understand that violations may lead to disqualification</span>
      </label>

      <button class="btn btn-primary w-full" style="justify-content:center;padding:12px;" onclick="if(document.getElementById('consent1').checked&&document.getElementById('consent2').checked){candStep('exam')}else{alert('Please check both consent boxes to proceed.')}">I Agree — Start Exam →</button>
    </div>
  </div>
`;

CAND.exam=()=>`
  <div class="exam-shell">
    <div class="exam-main">
      <div class="flex justify-between items-center mb-20">
        <div>
          <div class="exam-qnum">Question 1 of 20 · Technical</div>
          <div style="font-size:11px;color:#8B949E;margin-top:4px;">Senior Business Analyst Assessment</div>
        </div>
        <div class="flex items-center gap-16">
          <div style="background:#161B22;border:1px solid #30363D;border-radius:8px;padding:8px 16px;text-align:center;">
            <div style="font-family:'IBM Plex Mono',monospace;font-size:22px;font-weight:600;color:#F0F6FC;">58:32</div>
            <div style="font-size:10px;color:#8B949E;margin-top:2px;">Time Remaining</div>
          </div>
          <div style="background:#161B22;border:1px solid #30363D;border-radius:8px;padding:8px 16px;font-size:12px;display:flex;align-items:center;gap:6px;">
            <span class="pulse-dot"></span><span style="color:#3FB950;">Proctoring Active</span>
          </div>
        </div>
      </div>

      <div style="background:#161B22;border-radius:8px;height:6px;overflow:hidden;margin-bottom:24px;border:1px solid #30363D;">
        <div style="width:5%;height:100%;background:linear-gradient(90deg,#333D79,#5B6DB8);border-radius:8px;"></div>
      </div>

      <div class="exam-q-box">
        <div class="exam-qnum">Technical · SQL · Question 1 of 20</div>
        <div class="exam-qtext">You have two tables: <code style="background:#0D1117;padding:2px 6px;border-radius:4px;font-size:16px;">Orders (order_id, customer_id, total)</code> and <code style="background:#0D1117;padding:2px 6px;border-radius:4px;font-size:16px;">Customers (customer_id, name, city)</code>. Write a SQL query to find the top 5 customers by total order value, showing customer name, city, and their total spend.</div>
      </div>

      <div>
        <div style="color:#8B949E;font-size:11px;text-transform:uppercase;letter-spacing:.04em;margin-bottom:10px;">Your Answer</div>
        <textarea style="width:100%;background:#161B22;border:1px solid #30363D;border-radius:8px;padding:16px;color:#D7DAE3;font-family:'IBM Plex Mono',monospace;font-size:13px;min-height:180px;resize:vertical;outline:none;" placeholder="SELECT c.name, c.city, SUM(o.total) AS total_spend&#10;FROM customers c&#10;JOIN orders o ON c.customer_id = o.customer_id&#10;GROUP BY c.customer_id, c.name, c.city&#10;ORDER BY total_spend DESC&#10;LIMIT 5;"></textarea>
      </div>

      <div class="flex justify-between mt-16">
        <button class="btn btn-ghost btn-sm" style="color:#8B949E;border:1px solid #30363D;">← Previous</button>
        <div class="flex gap-8">
          <button class="btn btn-ghost btn-sm" style="color:#8B949E;border:1px solid #30363D;">Skip</button>
          <button class="btn btn-primary" onclick="candStep('submitted')">Save & Next →</button>
        </div>
      </div>
    </div>

    <div class="exam-side">
      <div>
        <div style="font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:#8B949E;margin-bottom:8px;">Live Webcam</div>
        <div class="cam-box">
          <div style="text-align:center;">📷<br><span style="font-size:10px;margin-top:6px;display:block;">Webcam Active<br>Face Detected ✓</span></div>
          <div style="position:absolute;top:8px;right:8px;background:#0D1117;border:1px solid #30363D;border-radius:4px;padding:3px 7px;font-size:10px;color:#3FB950;display:flex;align-items:center;gap:4px;"><span class="pulse-dot" style="width:5px;height:5px;"></span>REC</div>
        </div>
      </div>

      <div>
        <div style="font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:#8B949E;margin-bottom:8px;">Question Map</div>
        <div style="display:grid;grid-template-columns:repeat(5,1fr);gap:5px;">
          ${Array.from({length:20},(_,i)=>`<div style="width:100%;aspect-ratio:1;border-radius:5px;background:${i===0?'#333D79':i<3?'#2A2E3B':'#1B1E28'};border:1px solid ${i===0?'#4A5596':'#2A2E3B'};display:flex;align-items:center;justify-content:center;font-size:10px;font-family:'IBM Plex Mono',monospace;color:${i===0?'#fff':'#484F58'};cursor:pointer;">${i+1}</div>`).join('')}
        </div>
        <div class="flex gap-8 mt-8" style="font-size:10px;color:#484F58;flex-wrap:wrap;">
          <span style="display:flex;align-items:center;gap:4px;"><span style="width:8px;height:8px;border-radius:2px;background:#333D79;display:inline-block;"></span>Current</span>
          <span style="display:flex;align-items:center;gap:4px;"><span style="width:8px;height:8px;border-radius:2px;background:#2A2E3B;display:inline-block;"></span>Visited</span>
          <span style="display:flex;align-items:center;gap:4px;"><span style="width:8px;height:8px;border-radius:2px;background:#1B1E28;display:inline-block;"></span>Unvisited</span>
        </div>
      </div>

      <div>
        <div style="font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:#8B949E;margin-bottom:8px;">Security Status</div>
        ${[['Face Verified','✅ Matched','#3FB950'],['Tab Switches','0 detected','#3FB950'],['Full Screen','Active','#3FB950']].map(([l,v,c])=>`<div style="display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px solid #262A36;font-size:11.5px;"><span style="color:#8B949E;"></span><span style="color:${c};font-weight:600;">${v}</span></div>`).join('')}
      </div>

      <button class="btn btn-danger w-full" style="justify-content:center;margin-top:auto;" onclick="if(confirm('Submit exam? You cannot change answers after submission.'))candStep('submitted')">Submit Exam</button>
    </div>
  </div>
`;

CAND.submitted=()=>`
  <div class="cand-shell">
    <div class="cand-card" style="text-align:center;">
      <div style="font-size:60px;margin-bottom:16px;">🎉</div>
      <h2 style="font-size:24px;margin-bottom:8px;">Assessment Submitted!</h2>
      <p style="color:var(--slate);font-size:13px;margin-bottom:24px;">Thank you, Ananya. Your assessment has been successfully submitted and is being evaluated.</p>

      <div class="card card-pad mb-16" style="text-align:left;background:var(--green-light);border-color:var(--green);">
        ${[['✅ Assessment','Submitted successfully'],['📊 Evaluation','AI scoring in progress (5–10 min)'],['📧 Confirmation Email','Sent to ananya@email.com'],['💬 WhatsApp','Confirmation message sent'],['⏱️ Results','You will hear back within 3–5 business days']].map(([k,v])=>`<div class="check-row"><span style="font-size:13px;font-weight:600;color:var(--green);">${k}</span><span class="text-sm text-slate">${v}</span></div>`).join('')}
      </div>

      <div class="alert alert-indigo"><span class="alert-icon">ℹ️</span><span>HR will review your profile, ATS score, and assessment results before making a decision. You will be notified by Email and WhatsApp.</span></div>

      <div style="margin-top:24px;padding:16px;background:var(--paper);border-radius:8px;">
        <div style="font-size:12px;color:var(--slate);">Your Reference Number</div>
        <div style="font-family:'IBM Plex Mono',monospace;font-size:18px;font-weight:600;color:var(--indigo);margin-top:4px;">SYS-2026-BA-04012</div>
      </div>
    </div>
  </div>
`;

/* ===== INIT ===== */
showHR('dashboard');


  return {
    HR,
    CAND,
    kpi,
    vbar,
    hbar,
    pipeRow,
    scoreRow,
    catBadge,
    prefCard,
    stepEl,
    stepLine,
    tag,
    ring,
    radar,
    CANDS
  };
})();
