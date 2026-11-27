import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Sparkles, Zap, FileText, RotateCcw, Target, Mail,
  Wand2, MessageSquare, ChevronRight,
  Copy, CheckCheck, Star, TrendingUp, ArrowRight
} from "lucide-react";
import AppLayout from "../../components/layout/AppLayout.tsx";
import Button from "../../components/ui/Button.tsx";
import Badge from "../../components/ui/Badge.tsx";
import toast from "react-hot-toast";

type ToolId = "bullet" | "summary" | "cover" | "jdmatch" | "linkedin" | "interview" | "salary";

interface AITool {
  id: ToolId;
  label: string;
  icon: React.ElementType;
  description: string;
  color: string;
  bgColor: string;
  badge?: string;
}

const aiTools: AITool[] = [
  { id: "bullet", label: "Bullet Rewriter", icon: RotateCcw, description: "Transform weak bullets into STAR-method power statements", color: "text-indigo-400", bgColor: "bg-indigo-500/10", badge: "Most Used" },
  { id: "summary", label: "Summary Generator", icon: FileText, description: "Create compelling professional summaries tailored to any role", color: "text-purple-400", bgColor: "bg-purple-500/10" },
  { id: "cover", label: "Cover Letter AI", icon: Mail, description: "Generate personalized cover letters that get noticed", color: "text-teal-400", bgColor: "bg-teal-500/10", badge: "New" },
  { id: "jdmatch", label: "JD Matcher", icon: Target, description: "Match your resume to any job description instantly", color: "text-pink-400", bgColor: "bg-pink-500/10" },
  { id: "linkedin", label: "LinkedIn Optimizer", icon: TrendingUp, description: "Optimize your LinkedIn headline and about section", color: "text-blue-400", bgColor: "bg-blue-500/10" },
  { id: "interview", label: "Interview Prep", icon: MessageSquare, description: "Generate likely interview questions based on your resume", color: "text-emerald-400", bgColor: "bg-emerald-500/10", badge: "Beta" },
  { id: "salary", label: "Salary Negotiator", icon: Star, description: "Get salary insights and negotiation talking points", color: "text-amber-400", bgColor: "bg-amber-500/10", badge: "Beta" },
];

const mockOutputs: Record<ToolId, string> = {
  bullet: `• Architected and deployed a high-throughput microservices platform using Python and Go, processing 2M+ daily transactions with 99.9% uptime — reducing P95 latency by 35% and infrastructure costs by $45K/year (Jan 2022–Present)\n\n• Led cross-functional team of 8 engineers to rebuild the core data pipeline — delivering 3 weeks ahead of schedule and increasing data processing throughput by 4x\n\n• Implemented ML-driven caching layer using Redis that reduced database load by 60% and improved average API response time from 240ms to 85ms`,
  summary: `Results-driven Senior Software Engineer with 7+ years of experience designing and delivering scalable, cloud-native applications across fintech and SaaS domains. Expert in React, Python, TypeScript, and distributed systems — consistently delivering 30%+ performance improvements and measurable business impact. AWS Certified Solutions Architect with a proven track record of leading 10-person engineering teams and shipping products that serve millions of users. Passionate about clean architecture, developer experience, and building systems that scale.`,
  cover: `Dear Hiring Manager,\n\nI am writing to express my enthusiastic interest in the Senior Software Engineer position at [Company]. With 7+ years of hands-on experience building high-performance, cloud-native systems, I am confident I can make an immediate and lasting impact on your engineering team.\n\nAt Google, I led the re-architecture of a core data processing pipeline serving 50M+ users — reducing latency by 40% and cutting infrastructure costs by $200K annually. I thrive in complex technical environments where clean design meets real-world constraints.\n\nWhat excites me most about [Company] is your approach to [specific aspect of company]. Your engineering culture of shipping fast without sacrificing quality aligns perfectly with how I build software.\n\nI would love the opportunity to discuss how my experience can help [Company] achieve its ambitious goals.\n\nBest regards,\n[Your Name]`,
  jdmatch: `## 🎯 Match Score: 87/100 — Strong Match\n\n### ✅ Matched Keywords (18/22)\nReact · TypeScript · Node.js · Python · REST APIs · Microservices · Docker · AWS · CI/CD · Agile · System Design · Performance Optimization · Leadership · Code Review · Testing · PostgreSQL · Redis · Distributed Systems\n\n### ❌ Missing Keywords (4/22)\nGraphQL · Terraform · Kafka · gRPC\n\n### 📋 Recommendations\n1. **Add GraphQL** — mentioned 3x in JD, critical for this role\n2. **Include Terraform** — IaC experience is required, not preferred\n3. **Mention Kafka** — event streaming is core to their stack\n4. **Quantify more** — add 2-3 more metrics to your experience bullets\n5. **Move skills section up** — JD emphasizes technical skills early`,
  linkedin: `## 🔗 Optimized LinkedIn Profile\n\n### Headline (max 220 chars)\n**Senior Software Engineer · Building Scalable Cloud Systems · React · Python · AWS | Open to Senior/Staff roles at top-tier tech companies**\n\n### About Section\nI build distributed systems that serve millions — efficiently, reliably, and elegantly.\n\nWith 7+ years of hands-on engineering experience at Google and Stripe, I specialize in:\n→ Architecting microservices at scale (2M+ daily requests)\n→ Leading high-performing engineering teams (up to 10 engineers)\n→ Delivering measurable impact: -35% latency, -$200K infrastructure costs\n\nTech I love: React, TypeScript, Python, Go, AWS, Kubernetes, PostgreSQL\n\nCurrently: Open to Senior/Staff Engineer and Tech Lead roles at companies working on meaningful problems at scale.\n\n📬 DM me or connect — always happy to talk engineering.`,
  interview: `## 🎤 Likely Interview Questions\n\n### Technical (Based on Your Stack)\n1. "Walk me through how you designed the microservices architecture at Google. What were the key tradeoffs?"\n2. "How did you achieve the 40% latency reduction in the search indexing pipeline? What bottlenecks did you identify?"\n3. "Design a URL shortener that can handle 100M requests per day" (System Design)\n4. "How do you approach database sharding for a write-heavy workload?"\n5. "Explain your experience with Kubernetes — what are some challenges you've faced?"\n\n### Behavioral (STAR Method)\n1. "Tell me about a time you had to make a difficult technical decision under uncertainty"\n2. "Describe a situation where you had to push back on product requirements"\n3. "How did you handle a production incident? Walk me through your process"\n\n### Leadership\n1. "How do you onboard new engineers onto your team?"\n2. "Tell me about a time you had to deliver difficult feedback to a team member"`,
  salary: `## 💰 Salary Intelligence Report\n\n### Market Range for Senior Software Engineer (San Francisco, CA)\n- **25th Percentile**: $165,000 base\n- **50th Percentile**: $195,000 base ⭐ Your likely target\n- **75th Percentile**: $225,000 base\n- **Top 10% (FAANG-level)**: $250,000-$300,000 base\n\n### Total Compensation Estimate\n- Base: $185,000 - $210,000\n- Bonus: 10-20% ($18,500 - $42,000)\n- Equity (RSUs): $80,000 - $150,000/year\n- **Total TC: $283,500 - $402,000**\n\n### 🗣️ Negotiation Talking Points\n1. "Based on my research, the market range for this role in SF is $185-225K. Given my 7 years of experience and the specific impact I've had at Google..."\n2. Lead with your measurable impact: "I generated $200K in savings at Google in my first year"\n3. Always negotiate equity — it's often 3-5x more impactful than base salary`,
};

const containerVariants = {
  hidden: {},
  visible: { transition: { staggerChildren: 0.06 } },
};

const itemVariants = {
  hidden: { opacity: 0, y: 16 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.4, ease: "easeOut" } },
};

export default function AISuite() {
  const [activeTool, setActiveTool] = useState<ToolId>("bullet");
  const [input, setInput] = useState("");
  const [output, setOutput] = useState("");
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [usageCount, setUsageCount] = useState({ bullet: 24, summary: 11, cover: 7, jdmatch: 15, linkedin: 4, interview: 3, salary: 2 });

  const currentTool = aiTools.find((t) => t.id === activeTool)!;

  const handleGenerate = async () => {
    setLoading(true);
    setOutput("");
    await new Promise((r) => setTimeout(r, 1600));
    setOutput(mockOutputs[activeTool]);
    setUsageCount((prev) => ({ ...prev, [activeTool]: prev[activeTool] + 1 }));
    setLoading(false);
  };

  const handleCopy = () => {
    if (!output) return;
    navigator.clipboard.writeText(output);
    setCopied(true);
    toast.success("Copied to clipboard!");
    setTimeout(() => setCopied(false), 2000);
  };

  const placeholder: Record<ToolId, string> = {
    bullet: "Paste your current bullet point here...\n\nExample: 'Worked on backend systems using Python'",
    summary: "Describe your background, key skills, years of experience, and target role...",
    cover: "Enter the job title, company name, and any specific things you want to highlight...",
    jdmatch: "Paste the full job description here. The more complete, the better the analysis...",
    linkedin: "Paste your current LinkedIn headline and About section for optimization...",
    interview: "Paste your resume text or describe your experience and target role...",
    salary: "Enter your target role, years of experience, location, and any competing offers...",
  };

  return (
    <AppLayout>
      <div className="p-6 md:p-8 space-y-8">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg shadow-indigo-500/25">
                <Sparkles className="w-5 h-5 text-white" />
              </div>
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">AI Career Suite</h1>
            </div>
            <p className="text-slate-400 text-sm">7 AI-powered tools to supercharge every aspect of your job search</p>
          </div>
          <div className="flex items-center gap-2">
            <Badge variant="indigo">Gemini 2.5 Pro</Badge>
            <Badge variant="emerald" dot>Online</Badge>
          </div>
        </div>

        {/* Stats Row */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[
            { label: "AI Rewrites Today", value: "47", icon: RotateCcw, color: "text-indigo-400", bg: "bg-indigo-500/10" },
            { label: "Cover Letters", value: "7", icon: Mail, color: "text-teal-400", bg: "bg-teal-500/10" },
            { label: "JD Analyses", value: "15", icon: Target, color: "text-pink-400", bg: "bg-pink-500/10" },
            { label: "Tokens Used", value: "124K", icon: Zap, color: "text-amber-400", bg: "bg-amber-500/10" },
          ].map((stat) => (
            <div key={stat.label} className="glass-card p-4 rounded-xl flex items-center gap-3">
              <div className={`p-2 rounded-lg ${stat.bg}`}>
                <stat.icon className={`w-4 h-4 ${stat.color}`} />
              </div>
              <div>
                <div className="text-xl font-bold text-white">{stat.value}</div>
                <div className="text-xs text-slate-500">{stat.label}</div>
              </div>
            </div>
          ))}
        </div>

        {/* Main Layout */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Tool Selector */}
          <div className="lg:col-span-1 space-y-3">
            <h2 className="text-sm font-bold text-slate-400 uppercase tracking-wider px-1">AI Tools</h2>
            <motion.div
              variants={containerVariants}
              initial="hidden"
              animate="visible"
              className="space-y-2"
            >
              {aiTools.map((tool) => (
                <motion.button
                  key={tool.id}
                  variants={itemVariants}
                  onClick={() => { setActiveTool(tool.id); setOutput(""); setInput(""); }}
                  className={`w-full text-left p-4 rounded-xl border transition-all duration-200 flex items-center gap-3 group ${
                    activeTool === tool.id
                      ? "bg-indigo-500/10 border-indigo-500/30 shadow-lg shadow-indigo-500/10"
                      : "glass border-white/6 hover:border-white/12 hover:bg-white/3"
                  }`}
                >
                  <div className={`p-2 rounded-lg ${tool.bgColor} flex-shrink-0`}>
                    <tool.icon className={`w-4 h-4 ${tool.color}`} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className={`text-sm font-semibold ${activeTool === tool.id ? "text-white" : "text-slate-300"}`}>
                        {tool.label}
                      </span>
                      {tool.badge && (
                        <Badge variant={tool.badge === "New" ? "teal" : tool.badge === "Beta" ? "amber" : "indigo"} size="sm">
                          {tool.badge}
                        </Badge>
                      )}
                    </div>
                    <div className="text-xs text-slate-500 truncate mt-0.5">{tool.description}</div>
                  </div>
                  <div className="text-xs text-slate-600 flex-shrink-0">{usageCount[tool.id]}x</div>
                </motion.button>
              ))}
            </motion.div>
          </div>

          {/* Tool Workspace */}
          <div className="lg:col-span-2 space-y-4">
            {/* Tool Header */}
            <AnimatePresence mode="wait">
              <motion.div
                key={activeTool}
                initial={{ opacity: 0, y: -8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 8 }}
                transition={{ duration: 0.25 }}
                className="glass-card p-5 rounded-xl border border-white/6"
              >
                <div className="flex items-center gap-3 mb-4">
                  <div className={`p-2.5 rounded-xl ${currentTool.bgColor}`}>
                    <currentTool.icon className={`w-5 h-5 ${currentTool.color}`} />
                  </div>
                  <div>
                    <h2 className="text-lg font-bold text-white">{currentTool.label}</h2>
                    <p className="text-xs text-slate-400">{currentTool.description}</p>
                  </div>
                </div>

                {/* Input */}
                <div className="space-y-3">
                  <label className="text-xs font-semibold text-slate-400">Your Input</label>
                  <textarea
                    rows={6}
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    placeholder={placeholder[activeTool]}
                    className="input-premium textarea-premium w-full text-sm"
                  />
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] text-slate-600">{input.length} characters</span>
                    <Button
                      onClick={handleGenerate}
                      loading={loading}
                      variant="primary"
                      className="btn-glow"
                    >
                      {!loading && <Sparkles className="w-4 h-4 mr-2" />}
                      {loading ? "Generating..." : "Generate with AI"}
                    </Button>
                  </div>
                </div>
              </motion.div>
            </AnimatePresence>

            {/* Output */}
            <AnimatePresence mode="wait">
              {(loading || output) && (
                <motion.div
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.3 }}
                  className="glass-card p-5 rounded-xl border border-white/6 space-y-4"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                      <span className="text-sm font-semibold text-slate-300">
                        {loading ? "AI is generating..." : "Generated Output"}
                      </span>
                    </div>
                    {output && !loading && (
                      <div className="flex items-center gap-2">
                        <button
                          onClick={handleCopy}
                          className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-indigo-400 transition-colors px-2 py-1 rounded-lg hover:bg-indigo-500/10"
                        >
                          {copied ? <CheckCheck className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                          {copied ? "Copied!" : "Copy"}
                        </button>
                        <button
                          onClick={handleGenerate}
                          className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-indigo-400 transition-colors px-2 py-1 rounded-lg hover:bg-indigo-500/10"
                        >
                          <RotateCcw className="w-3.5 h-3.5" />
                          Regenerate
                        </button>
                      </div>
                    )}
                  </div>

                  {loading ? (
                    <div className="space-y-3">
                      {[100, 85, 92, 70, 88].map((w, i) => (
                        <div key={i} className="skeleton h-3 rounded" style={{ width: `${w}%` }} />
                      ))}
                    </div>
                  ) : (
                    <div className="bg-white/2 border border-white/6 rounded-xl p-4 text-sm text-slate-300 leading-relaxed whitespace-pre-wrap font-mono text-xs">
                      {output}
                    </div>
                  )}

                  {output && !loading && (
                    <div className="flex gap-2 pt-1">
                      <Button variant="primary" size="sm" className="flex-1">
                        <ArrowRight className="w-3.5 h-3.5 mr-1.5" />
                        Apply to Resume
                      </Button>
                      <Button variant="outline" size="sm" onClick={handleCopy}>
                        {copied ? <CheckCheck className="w-3.5 h-3.5 mr-1" /> : <Copy className="w-3.5 h-3.5 mr-1" />}
                        Copy All
                      </Button>
                    </div>
                  )}
                </motion.div>
              )}
            </AnimatePresence>

            {/* Tips */}
            {!output && !loading && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="glass-card p-5 rounded-xl border border-white/6"
              >
                <h3 className="text-sm font-bold text-slate-400 mb-3 flex items-center gap-2">
                  <Wand2 className="w-4 h-4 text-indigo-400" />
                  Tips for better results
                </h3>
                <ul className="space-y-2">
                  {[
                    "Be specific — include metrics, technologies, and context",
                    "Paste the exact job description for JD Matcher analysis",
                    "For bullet rewrites, include the original weak bullet",
                    "Mention target companies to personalize cover letters",
                  ].map((tip, i) => (
                    <li key={i} className="flex items-start gap-2 text-xs text-slate-500">
                      <ChevronRight className="w-3.5 h-3.5 text-indigo-400 mt-0.5 flex-shrink-0" />
                      {tip}
                    </li>
                  ))}
                </ul>
              </motion.div>
            )}
          </div>
        </div>
      </div>
    </AppLayout>
  );
}
