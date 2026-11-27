import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, Sparkles, FileText, RotateCcw, Target, ChevronRight } from "lucide-react";
import Button from "../ui/Button.tsx";
import axios from "axios";

const API_BASE = "http://127.0.0.1:8000/api/v1";

interface AISuggestionPanelProps {
  isOpen: boolean;
  onClose: () => void;
  currentBullet?: string;
  currentSummary?: string;
  jobTitle?: string;
}

type TabId = "bullet" | "summary" | "cover" | "jdmatch";

const tabs: { id: TabId; label: string; icon: React.ElementType; color: string }[] = [
  { id: "bullet", label: "Bullet Rewrite", icon: RotateCcw, color: "text-indigo-400" },
  { id: "summary", label: "Summary", icon: FileText, color: "text-purple-400" },
  { id: "cover", label: "Cover Letter", icon: Sparkles, color: "text-teal-400" },
  { id: "jdmatch", label: "JD Match", icon: Target, color: "text-pink-400" },
];

const mockOutputs: Record<TabId, string> = {
  bullet: `• Architected and deployed a high-throughput microservices platform using Python and Go, processing 2M+ daily requests with 99.9% uptime — reducing latency by 35% and infrastructure costs by $45K/year\n• Led cross-functional team of 8 engineers to deliver a real-time analytics dashboard 3 weeks ahead of schedule, driving 28% increase in user engagement metrics`,
  summary: `Results-driven Senior Software Engineer with 7+ years of experience designing and delivering scalable, cloud-native applications across fintech and SaaS domains. Expert in React, Python, and distributed systems — consistently delivering 30%+ performance improvements. Proven leader of 10-person engineering teams with a track record of shipping products that serve millions of users. AWS Certified Solutions Architect.`,
  cover: `Dear Hiring Manager,\n\nI am writing to express my enthusiastic interest in the Senior Software Engineer position at [Company Name]. With over 7 years of hands-on experience in building high-performance, cloud-native applications, I believe I am uniquely positioned to contribute meaningfully to your engineering team.\n\nIn my current role at [Current Company], I led the complete re-architecture of our core processing pipeline — migrating from a monolithic system to microservices — resulting in a 40% reduction in deployment time and a 35% improvement in system throughput. This initiative saved $120K annually in infrastructure costs.\n\nI am particularly drawn to [Company Name]'s mission and your innovative approach to [industry area]. I am excited about the opportunity to bring my technical expertise and leadership experience to your team.\n\nThank you for considering my application. I look forward to the opportunity to discuss how I can contribute to your continued success.\n\nBest regards,\n[Your Name]`,
  jdmatch: `## Match Analysis: 82% Match\n\n✅ **Matched Keywords (18/22):**\nReact, TypeScript, Node.js, Python, REST APIs, Microservices, Docker, Kubernetes, AWS, CI/CD, Agile, System Design, Performance Optimization, Team Leadership, Code Review, Testing\n\n❌ **Missing Keywords (4/22):**\nGraphQL, Terraform, Kafka, gRPC\n\n### Recommendations:\n1. Add GraphQL experience to your skills section\n2. Mention any Kafka or event streaming experience\n3. Include Terraform in your infrastructure/DevOps skills\n4. Consider adding "gRPC" if you have worked with it`,
};

export default function AISuggestionPanel({
  isOpen,
  onClose,
  currentBullet = "Developed distributed services using Python and Go",
  currentSummary = "Experienced software engineer with Python and React",
  jobTitle = "Senior Software Engineer",
}: AISuggestionPanelProps) {
  const [activeTab, setActiveTab] = useState<TabId>("bullet");
  const [jdInput, setJdInput] = useState("");
  const [output, setOutput] = useState<string>("");
  const [loading, setLoading] = useState(false);

  const handleGenerate = async () => {
    setLoading(true);
    setOutput("");
    try {
      if (activeTab === "cover") {
        const res = await axios.post(`${API_BASE}/workflow/generate-cover-letter`, {
          resume_id: "123e4567-e89b-12d3-a456-426614174000",
          jd_text: jobTitle || jdInput || "Generic Job Description"
        });
        setOutput(res.data.data.cover_letter || res.data.data);
      } else if (activeTab === "bullet") {
        const res = await axios.post(`${API_BASE}/workflow/rewrite-bullet`, {
          bullet_point: config.inputValue,
          role_context: jobTitle || ""
        });
        const suggestions = res.data.data.suggestions || [];
        setOutput(suggestions.map((s: string) => `• ${s}`).join('\n\n'));
      } else {
        await new Promise((r) => setTimeout(r, 1400));
        setOutput(mockOutputs[activeTab]);
      }
    } catch (e) {
      setOutput(`Error: Failed to generate ${activeTab}.`);
    }
    setLoading(false);
  };

  const tabConfig = {
    bullet: {
      inputLabel: "Current Bullet Point",
      inputValue: currentBullet,
      inputType: "textarea" as const,
      placeholder: "Paste your current bullet point here...",
      generateLabel: "✨ AI Rewrite Bullet",
    },
    summary: {
      inputLabel: "Current Summary / Context",
      inputValue: currentSummary,
      inputType: "textarea" as const,
      placeholder: "Paste your current summary or key skills/experience...",
      generateLabel: "✨ Generate Professional Summary",
    },
    cover: {
      inputLabel: "Job Title & Company",
      inputValue: jobTitle,
      inputType: "input" as const,
      placeholder: "e.g. Senior Software Engineer at Google",
      generateLabel: "✨ Generate Cover Letter",
    },
    jdmatch: {
      inputLabel: "Paste Job Description",
      inputValue: jdInput,
      inputType: "textarea" as const,
      placeholder: "Paste the full job description here for analysis...",
      generateLabel: "🎯 Analyze Match Score",
    },
  };

  const config = tabConfig[activeTab];

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/50 backdrop-blur-sm z-40"
            onClick={onClose}
          />

          {/* Panel */}
          <motion.div
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", damping: 28, stiffness: 300 }}
            className="fixed top-0 right-0 h-screen w-[420px] z-50 glass-sidebar border-l border-white/8 flex flex-col"
          >
            {/* Header */}
            <div className="h-16 px-5 flex items-center justify-between border-b border-white/8 flex-shrink-0">
              <div className="flex items-center gap-2.5">
                <div className="w-7 h-7 rounded-lg bg-gradient-to-tr from-indigo-500 to-purple-600 flex items-center justify-center">
                  <Sparkles className="w-3.5 h-3.5 text-white" />
                </div>
                <div>
                  <div className="text-sm font-bold text-white">AI Career Engine</div>
                  <div className="text-[10px] text-slate-500">Powered by Gemini</div>
                </div>
              </div>
              <button
                onClick={onClose}
                className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/8 transition-all duration-200"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Tabs */}
            <div className="px-5 pt-4 pb-0 flex-shrink-0">
              <div className="flex gap-1 bg-white/3 border border-white/6 rounded-xl p-1">
                {tabs.map((tab) => (
                  <button
                    key={tab.id}
                    onClick={() => { setActiveTab(tab.id); setOutput(""); }}
                    className={`flex-1 flex flex-col items-center gap-1 py-2 px-1 rounded-lg text-[10px] font-semibold transition-all duration-200 ${
                      activeTab === tab.id
                        ? "bg-indigo-500/15 border border-indigo-500/25 text-white"
                        : "text-slate-500 hover:text-slate-300"
                    }`}
                  >
                    <tab.icon className={`w-3.5 h-3.5 ${activeTab === tab.id ? tab.color : ""}`} />
                    {tab.label.split(" ")[0]}
                  </button>
                ))}
              </div>
            </div>

            {/* Content */}
            <div className="flex-1 overflow-y-auto p-5 space-y-4">
              {/* Input */}
              <div className="space-y-2">
                <label className="text-xs font-semibold text-slate-400">{config.inputLabel}</label>
                {config.inputType === "textarea" ? (
                  <textarea
                    rows={4}
                    defaultValue={activeTab !== "jdmatch" ? config.inputValue : ""}
                    onChange={(e) => activeTab === "jdmatch" && setJdInput(e.target.value)}
                    placeholder={config.placeholder}
                    className="input-premium textarea-premium w-full text-xs"
                  />
                ) : (
                  <input
                    type="text"
                    defaultValue={config.inputValue}
                    placeholder={config.placeholder}
                    className="input-premium w-full text-xs"
                  />
                )}
              </div>

              {/* Generate Button */}
              <Button
                onClick={handleGenerate}
                loading={loading}
                className="w-full btn-glow"
                variant="primary"
              >
                {!loading && <Sparkles className="w-4 h-4 mr-2" />}
                {loading ? "Generating..." : config.generateLabel}
              </Button>

              {/* Output */}
              <AnimatePresence mode="wait">
                {loading && (
                  <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="flex flex-col gap-3"
                  >
                    {[1,2,3].map(i => (
                      <div key={i} className="skeleton h-4 rounded" style={{ width: `${70+i*10}%` }} />
                    ))}
                  </motion.div>
                )}
                {output && !loading && (
                  <motion.div
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.3 }}
                    className="space-y-3"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-emerald-400">✓ Generated Output</span>
                      <button
                        onClick={() => navigator.clipboard.writeText(output)}
                        className="text-[10px] text-slate-500 hover:text-indigo-400 transition-colors flex items-center gap-1"
                      >
                        <ChevronRight className="w-3 h-3" /> Copy
                      </button>
                    </div>
                    <div className="bg-white/3 border border-white/8 rounded-xl p-4 text-xs text-slate-300 leading-relaxed whitespace-pre-wrap font-mono">
                      {output}
                    </div>
                    <div className="flex gap-2">
                      <Button variant="primary" size="sm" className="flex-1 text-xs">
                        ✓ Apply to Resume
                      </Button>
                      <Button variant="outline" size="sm" onClick={handleGenerate} className="text-xs">
                        Regenerate
                      </Button>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* Footer */}
            <div className="px-5 py-3 border-t border-white/8 flex-shrink-0">
              <div className="flex items-center gap-2 text-[10px] text-slate-500">
                <div className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                AI model: Gemini 2.5 Pro · All outputs are suggestions — review before applying
              </div>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
