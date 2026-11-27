import { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import { motion, AnimatePresence, useInView } from 'framer-motion';
import {
  Sparkles,
  Layers,
  FileCheck,
  LayoutTemplate,
  FileDown,
  Shield,
  CheckCircle,
  X,
  ChevronDown,
  Star,
  Menu,
  ArrowRight,
  Play,
  Zap,
  Users,
  BarChart3,
} from 'lucide-react';

// ─── Animation Variants ─────────────────────────────────────────────────────

const containerVariants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { staggerChildren: 0.12, delayChildren: 0.1 },
  },
};

const itemVariants = {
  hidden: { opacity: 0, y: 32 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.6, ease: [0.22, 1, 0.36, 1] },
  },
};

const fadeUp = {
  hidden: { opacity: 0, y: 24 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.7, ease: [0.22, 1, 0.36, 1] } },
};

// ─── Animated Counter ────────────────────────────────────────────────────────

function AnimatedCounter({
  target,
  suffix = '',
  prefix = '',
  duration = 2000,
}: {
  target: number;
  suffix?: string;
  prefix?: string;
  duration?: number;
}) {
  const [count, setCount] = useState(0);
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true });

  useEffect(() => {
    if (!inView) return;
    let start = 0;
    const step = Math.ceil(target / (duration / 16));
    const timer = setInterval(() => {
      start += step;
      if (start >= target) {
        setCount(target);
        clearInterval(timer);
      } else {
        setCount(start);
      }
    }, 16);
    return () => clearInterval(timer);
  }, [inView, target, duration]);

  return (
    <span ref={ref}>
      {prefix}
      {count.toLocaleString()}
      {suffix}
    </span>
  );
}

// ─── Feature Cards Data ──────────────────────────────────────────────────────

const features = [
  {
    icon: Layers,
    color: 'from-indigo-500 to-indigo-700',
    glow: 'shadow-indigo-500/30',
    title: 'Resume Input Hub',
    desc: 'Paste job descriptions, upload existing resumes, or start fresh. Our hub intelligently parses and structures all your career data automatically.',
  },
  {
    icon: Sparkles,
    color: 'from-teal-500 to-teal-700',
    glow: 'shadow-teal-500/30',
    title: 'AI Career Engine',
    desc: 'Powered by the latest LLMs, our engine rewrites your bullets with quantified impact, tailoring every word to the target role and industry.',
  },
  {
    icon: FileCheck,
    color: 'from-purple-500 to-purple-700',
    glow: 'shadow-purple-500/30',
    title: 'ATS Intelligence',
    desc: 'Real-time ATS scoring against 200+ Applicant Tracking Systems. Pinpoint missing keywords and format issues before you apply.',
  },
  {
    icon: LayoutTemplate,
    color: 'from-pink-500 to-pink-700',
    glow: 'shadow-pink-500/30',
    title: 'Resume Design Studio',
    desc: 'Choose from 50+ recruiter-approved templates. Customise fonts, colors, and layouts with a live preview — no design skills needed.',
  },
  {
    icon: FileDown,
    color: 'from-blue-500 to-blue-700',
    glow: 'shadow-blue-500/30',
    title: 'Export & Delivery',
    desc: 'One-click export to pixel-perfect PDF, Word (.docx), or plain-text. Share via unique public link or send directly to recruiters.',
  },
  {
    icon: Shield,
    color: 'from-emerald-500 to-emerald-700',
    glow: 'shadow-emerald-500/30',
    title: 'Enterprise Security',
    desc: 'SOC 2 Type II certified, end-to-end 256-bit encryption, and GDPR compliant. Your career data stays 100% private and secure.',
  },
];

// ─── Pricing Data ────────────────────────────────────────────────────────────

const plans = [
  {
    name: 'Free',
    monthlyPrice: 0,
    annualPrice: 0,
    badge: null,
    featured: false,
    color: 'from-slate-600 to-slate-700',
    features: [
      { label: '2 Active Resumes', included: true },
      { label: 'Basic Templates (5)', included: true },
      { label: 'ATS Score Check', included: true },
      { label: 'PDF Export', included: true },
      { label: 'AI Rewriting', included: false },
      { label: 'Unlimited Resumes', included: false },
      { label: 'Priority Support', included: false },
    ],
  },
  {
    name: 'Pro',
    monthlyPrice: 19,
    annualPrice: 15,
    badge: 'Most Popular',
    featured: true,
    color: 'from-indigo-500 to-purple-600',
    features: [
      { label: 'Unlimited Resumes', included: true },
      { label: 'All 50+ Templates', included: true },
      { label: 'Advanced ATS Analysis', included: true },
      { label: 'PDF + Word Export', included: true },
      { label: 'AI Rewriting Engine', included: true },
      { label: 'LinkedIn Import', included: true },
      { label: 'Priority Support', included: true },
    ],
  },
  {
    name: 'Enterprise',
    monthlyPrice: 49,
    annualPrice: 39,
    badge: 'Teams',
    featured: false,
    color: 'from-teal-500 to-emerald-600',
    features: [
      { label: 'Everything in Pro', included: true },
      { label: 'Unlimited Team Seats', included: true },
      { label: 'Custom Branding', included: true },
      { label: 'REST API Access', included: true },
      { label: 'SSO / SAML', included: true },
      { label: 'Dedicated Account Manager', included: true },
      { label: 'SLA Guarantee', included: true },
    ],
  },
];

// ─── Testimonial Data ────────────────────────────────────────────────────────

const testimonials = [
  {
    quote:
      "ResumeAI completely transformed my job search. Within two weeks of using it, I landed three interviews at top-tier companies. The ATS optimization is unreal — I got a 94% match score on my first try.",
    name: 'Sarah K.',
    title: 'Product Manager at Meta',
    initials: 'SK',
    gradient: 'from-indigo-500 to-purple-600',
  },
  {
    quote:
      "I was skeptical at first, but the AI rewriting feature blew me away. It turned my bland job descriptions into compelling achievement stories with real metrics. Got my Stripe offer within 3 weeks.",
    name: 'Marcus T.',
    title: 'Senior SWE at Stripe',
    initials: 'MT',
    gradient: 'from-teal-500 to-emerald-600',
  },
  {
    quote:
      "As an ML engineer, I needed a resume that spoke both technical and business language. ResumeAI nailed it. The ATS score jumped from 61% to 92% after one AI pass. Absolutely worth it.",
    name: 'Priya N.',
    title: 'ML Engineer at OpenAI',
    initials: 'PN',
    gradient: 'from-pink-500 to-rose-600',
  },
];

// ─── FAQ Data ────────────────────────────────────────────────────────────────

const faqs = [
  {
    q: 'What is ATS and why does it matter?',
    a: "An Applicant Tracking System (ATS) is software used by 99% of Fortune 500 companies to automatically filter resumes before a human ever sees them. If your resume isn't ATS-optimized, it may be rejected before reaching a recruiter. Our AI ensures you pass every major ATS with flying colors.",
  },
  {
    q: 'How does the AI rewriting engine work?',
    a: "You paste in a job description and your existing experience. Our AI analyzes the role's requirements, extracts key competencies and keywords, then rewrites your bullet points to quantify achievements, align with the target role, and naturally integrate ATS keywords — all in seconds.",
  },
  {
    q: 'Is my personal and career data secure?',
    a: 'Absolutely. We are SOC 2 Type II certified and ISO 27001 compliant. All data is encrypted at rest with AES-256 and in transit with TLS 1.3. We never sell your data or use it to train models without explicit consent. You can delete all your data at any time.',
  },
  {
    q: 'What export formats are supported?',
    a: 'Free plan users get pixel-perfect PDF exports. Pro and Enterprise users additionally get Word (.docx) exports for easy editing, plain-text for online applications, and a shareable public link. All exports are ATS-tested and formatted to recruiter standards.',
  },
  {
    q: 'What are the limits on the free plan?',
    a: 'The free plan lets you create up to 2 active resumes, access 5 basic templates, run ATS checks, and export to PDF. AI rewriting, advanced templates, and Word export are Pro features. You can upgrade anytime and your free resumes will be preserved.',
  },
];

// ─── Trust Badge Data ────────────────────────────────────────────────────────

const trustBadges = [
  { label: 'SOC2 Certified' },
  { label: 'GDPR Compliant' },
  { label: '256-bit Encrypted' },
  { label: 'ISO 27001' },
  { label: '99.9% Uptime' },
];

// ─── Main Component ──────────────────────────────────────────────────────────

export default function Landing() {
  const [scrolled, setScrolled] = useState(false);
  const [isAnnual, setIsAnnual] = useState(false);
  const [openFaq, setOpenFaq] = useState<number | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40);
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  return (
    <div className="min-h-screen gradient-bg-radial text-slate-100 overflow-x-hidden">

      {/* ═══════════════════════════════════════════════════════════════════
          1. STICKY NAVBAR
      ═══════════════════════════════════════════════════════════════════ */}
      <header
        className={`fixed top-0 left-0 right-0 z-50 transition-all duration-300 ${
          scrolled ? 'glass-card border-b border-white/10 shadow-2xl' : 'bg-transparent'
        }`}
      >
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          {/* Logo */}
          <Link to="/" className="flex items-center gap-2.5 group">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg shadow-indigo-500/40 group-hover:scale-110 transition-transform">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="text-xl font-bold tracking-tight">
              SYS <span className="gradient-text">AI</span>
            </span>
          </Link>

          {/* Desktop Nav */}
          <nav className="hidden md:flex items-center gap-8">
            {['Features', 'Pricing', 'Templates', 'ATS Check'].map((item) => (
              <a
                key={item}
                href={item === 'Pricing' ? '#pricing' : `#${item.toLowerCase().replace(' ', '-')}`}
                className="text-sm text-slate-300 hover:text-white transition-colors duration-200 relative group"
              >
                {item}
                <span className="absolute -bottom-1 left-0 w-0 h-px bg-gradient-to-r from-indigo-400 to-purple-400 group-hover:w-full transition-all duration-300" />
              </a>
            ))}
          </nav>

          {/* CTA Buttons */}
          <div className="hidden md:flex items-center gap-3">
            <Link
              to="/login"
              className="text-sm text-slate-300 hover:text-white transition-colors px-4 py-2 rounded-lg hover:bg-white/5"
            >
              Sign In
            </Link>
            <Link
              to="/register"
              className="text-sm font-semibold bg-gradient-to-r from-indigo-500 to-purple-600 hover:from-indigo-400 hover:to-purple-500 text-white px-5 py-2 rounded-xl shadow-lg shadow-indigo-500/30 hover:shadow-indigo-500/50 transition-all duration-200 hover:scale-105"
            >
              Get Started →
            </Link>
          </div>

          {/* Mobile Menu Button */}
          <button
            onClick={() => setMenuOpen(!menuOpen)}
            className="md:hidden p-2 rounded-lg hover:bg-white/10 transition-colors"
          >
            <Menu className="w-5 h-5" />
          </button>
        </div>

        {/* Mobile Menu */}
        <AnimatePresence>
          {menuOpen && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
              exit={{ opacity: 0, height: 0 }}
              className="md:hidden border-t border-white/10 glass-card"
            >
              <div className="px-6 py-4 flex flex-col gap-4">
                {['Features', 'Pricing', 'Templates', 'ATS Check'].map((item) => (
                  <a
                    key={item}
                    href={`#${item.toLowerCase().replace(' ', '-')}`}
                    className="text-sm text-slate-300 hover:text-white transition-colors"
                    onClick={() => setMenuOpen(false)}
                  >
                    {item}
                  </a>
                ))}
                <div className="flex gap-3 pt-2 border-t border-white/10">
                  <Link to="/login" className="flex-1 text-center text-sm py-2 rounded-lg border border-white/20 hover:bg-white/10 transition-colors">
                    Sign In
                  </Link>
                  <Link to="/register" className="flex-1 text-center text-sm py-2 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 font-semibold transition-all hover:scale-105">
                    Get Started
                  </Link>
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </header>

      {/* ═══════════════════════════════════════════════════════════════════
          2. HERO SECTION
      ═══════════════════════════════════════════════════════════════════ */}
      <section
        id="hero"
        className="relative min-h-screen flex items-center pt-24 pb-16 overflow-hidden"
      >
        {/* Animated Blobs */}
        <div className="hero-blob top-20 -left-32 w-96 h-96 bg-indigo-500/20 rounded-full" />
        <div className="hero-blob bottom-10 -right-40 w-[500px] h-[500px] bg-purple-500/15 rounded-full" />
        <div className="hero-blob top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-teal-500/8 rounded-full" />

        <div className="max-w-7xl mx-auto px-6 w-full">
          <div className="grid lg:grid-cols-2 gap-16 items-center">
            {/* Left Column */}
            <motion.div
              variants={containerVariants}
              initial="hidden"
              animate="visible"
              className="flex flex-col gap-6"
            >
              {/* Badge */}
              <motion.div variants={itemVariants}>
                <span className="badge-indigo inline-flex items-center gap-2 text-sm font-medium px-4 py-1.5 rounded-full">
                  🔥 Next-Gen AI Career Engine v2.0
                </span>
              </motion.div>

              {/* Headline */}
              <motion.h1
                variants={itemVariants}
                className="text-5xl xl:text-7xl font-extrabold leading-tight tracking-tight"
              >
                SYS AI
                <br />
                Recruitment <span className="gradient-text">Platform</span>
              </motion.h1>

              {/* Subtitle */}
              <motion.p
                variants={itemVariants}
                className="text-lg text-slate-400 max-w-xl leading-relaxed"
              >
                The most powerful AI-driven resume builder on the planet. Craft ATS-optimized,
                role-tailored resumes in minutes — not hours. Used by professionals at Google,
                Amazon, Tesla, and 50,000+ companies worldwide.
              </motion.p>

              {/* CTA Buttons */}
              <motion.div variants={itemVariants} className="flex flex-wrap gap-4">
                <Link
                  to="/jobs"
                  className="group flex items-center gap-2 bg-gradient-to-r from-indigo-500 to-purple-600 hover:from-indigo-400 hover:to-purple-500 text-white font-bold px-7 py-3.5 rounded-2xl shadow-2xl shadow-indigo-500/40 hover:shadow-indigo-500/60 transition-all duration-300 hover:scale-105 hover:-translate-y-0.5"
                >
                  View Open Positions
                  <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
                </Link>
                <button className="group flex items-center gap-2.5 border border-white/20 hover:border-white/40 backdrop-blur-sm bg-white/5 hover:bg-white/10 text-white font-semibold px-7 py-3.5 rounded-2xl transition-all duration-300 hover:scale-105">
                  <div className="w-7 h-7 rounded-full bg-gradient-to-br from-indigo-400 to-purple-500 flex items-center justify-center">
                    <Play className="w-3 h-3 text-white fill-white" />
                  </div>
                  Watch Demo
                </button>
              </motion.div>

              {/* Stats Row */}
              <motion.div
                variants={itemVariants}
                className="flex flex-wrap gap-6 pt-4 border-t border-white/10"
              >
                {[
                  { icon: BarChart3, label: '95% ATS Pass Rate', color: 'text-emerald-400' },
                  { icon: Users, label: '50K+ Resumes Built', color: 'text-indigo-400' },
                  { icon: Zap, label: '10x Faster', color: 'text-yellow-400' },
                  { icon: Star, label: '4.9★ Rating', color: 'text-pink-400' },
                ].map(({ icon: Icon, label, color }) => (
                  <div key={label} className="flex items-center gap-2">
                    <Icon className={`w-4 h-4 ${color}`} />
                    <span className="text-sm text-slate-300 font-medium">{label}</span>
                  </div>
                ))}
              </motion.div>
            </motion.div>

            {/* Right Column — Floating Resume Mockup */}
            <motion.div
              initial={{ opacity: 0, x: 60 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1], delay: 0.3 }}
              className="relative flex items-center justify-center"
            >
              <motion.div
                animate={{ y: [0, -14, 0] }}
                transition={{ duration: 4, repeat: Infinity, ease: 'easeInOut' }}
                className="relative"
              >
                {/* Glow Ring */}
                <div className="absolute inset-0 rounded-3xl bg-gradient-to-br from-indigo-500/30 to-purple-600/20 blur-2xl scale-110" />

                {/* Resume Card */}
                <div className="glass-card rounded-3xl p-6 w-[340px] xl:w-[400px] relative shadow-2xl shadow-black/40 border border-white/15">
                  {/* ATS Score Badge */}
                  <div className="absolute -top-4 -right-4 z-10">
                    <div className="bg-gradient-to-r from-emerald-500 to-teal-500 text-white text-sm font-bold px-4 py-2 rounded-2xl shadow-xl shadow-emerald-500/40 flex items-center gap-1.5 animate-float">
                      <span className="text-lg">✓</span>
                      88% ATS
                    </div>
                  </div>

                  {/* Mockup Header */}
                  <div className="flex items-center gap-3 mb-5">
                    <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-xl font-bold shadow-lg">
                      JD
                    </div>
                    <div className="flex-1">
                      <div className="h-4 bg-white/20 rounded-full w-32 mb-2" />
                      <div className="h-3 bg-white/10 rounded-full w-24" />
                    </div>
                  </div>

                  {/* Divider */}
                  <div className="h-px bg-gradient-to-r from-indigo-500/50 to-transparent mb-4" />

                  {/* Section Label */}
                  <div className="text-xs font-semibold text-indigo-400 uppercase tracking-widest mb-3">
                    Experience
                  </div>

                  {/* Skeleton Bars */}
                  {[0.9, 0.7, 0.85, 0.6, 0.75, 0.5].map((w, i) => (
                    <div
                      key={i}
                      className="h-2.5 bg-white/10 rounded-full mb-2 last:mb-0"
                      style={{ width: `${w * 100}%` }}
                    />
                  ))}

                  <div className="mt-5 text-xs font-semibold text-indigo-400 uppercase tracking-widest mb-3">
                    Skills
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {['React', 'TypeScript', 'AWS', 'Python', 'SQL'].map((skill) => (
                      <span
                        key={skill}
                        className="text-xs bg-indigo-500/20 border border-indigo-500/30 text-indigo-300 px-2.5 py-1 rounded-lg font-medium"
                      >
                        {skill}
                      </span>
                    ))}
                  </div>

                  {/* Progress bar */}
                  <div className="mt-5">
                    <div className="flex items-center justify-between text-xs mb-1.5">
                      <span className="text-slate-400">ATS Optimization</span>
                      <span className="text-emerald-400 font-semibold">88%</span>
                    </div>
                    <div className="h-2 bg-white/10 rounded-full overflow-hidden">
                      <motion.div
                        initial={{ width: 0 }}
                        animate={{ width: '88%' }}
                        transition={{ duration: 1.5, delay: 1, ease: 'easeOut' }}
                        className="h-full bg-gradient-to-r from-emerald-500 to-teal-400 rounded-full"
                      />
                    </div>
                  </div>
                </div>

                {/* Floating Elements */}
                <motion.div
                  animate={{ y: [0, -8, 0], x: [0, 4, 0] }}
                  transition={{ duration: 3, repeat: Infinity, ease: 'easeInOut', delay: 1 }}
                  className="absolute -bottom-6 -left-6 glass-card rounded-2xl px-4 py-3 border border-white/15 shadow-xl"
                >
                  <div className="flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-yellow-400" />
                    <span className="text-xs font-semibold text-slate-200">AI Optimized</span>
                  </div>
                </motion.div>
              </motion.div>
            </motion.div>
          </div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════════════════════
          3. STATS COUNTER SECTION
      ═══════════════════════════════════════════════════════════════════ */}
      <section id="stats" className="py-20 relative">
        <div className="max-w-7xl mx-auto px-6">
          <motion.div
            variants={containerVariants}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.2 }}
            className="grid grid-cols-2 lg:grid-cols-4 gap-6"
          >
            {[
              {
                target: 50000,
                suffix: '+',
                label: 'Resumes Created',
                color: 'text-indigo-400',
                icon: '📄',
              },
              {
                target: 95,
                suffix: '%',
                label: 'ATS Pass Rate',
                color: 'text-emerald-400',
                icon: '✅',
              },
              {
                target: 10,
                suffix: 'x',
                label: 'Faster Than Manual',
                color: 'text-yellow-400',
                icon: '⚡',
              },
              {
                target: 49,
                prefix: '4.',
                suffix: '★',
                label: 'Average Rating',
                color: 'text-pink-400',
                icon: '⭐',
              },
            ].map(({ target, suffix, prefix, label, color, icon }, i) => (
              <motion.div
                key={label}
                variants={itemVariants}
                className="glass-card glass-hover rounded-2xl p-6 text-center border border-white/10 shadow-xl relative overflow-hidden group"
              >
                {/* Background Glow */}
                <div className="absolute inset-0 bg-gradient-to-br from-white/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                <div className="text-3xl mb-3">{icon}</div>
                <div className={`text-4xl font-extrabold ${color} mb-2 tabular-nums`}>
                  <AnimatedCounter
                    target={target}
                    suffix={suffix}
                    prefix={prefix}
                    duration={i === 0 ? 2500 : 1800}
                  />
                </div>
                <div className="text-slate-400 text-sm font-medium">{label}</div>
              </motion.div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════════════════════
          4. FEATURES SECTION
      ═══════════════════════════════════════════════════════════════════ */}
      <section id="features" className="py-24 relative">
        <div className="max-w-7xl mx-auto px-6">
          {/* Section Header */}
          <motion.div
            variants={fadeUp}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.2 }}
            className="text-center mb-16"
          >
            <span className="badge-emerald inline-block mb-4 text-xs font-semibold uppercase tracking-widest px-4 py-1.5 rounded-full">
              Pentagon Framework
            </span>
            <h2 className="text-4xl xl:text-5xl font-extrabold mb-5 leading-tight">
              Everything You Need to
              <br />
              <span className="gradient-text">Win Your Job Search</span>
            </h2>
            <p className="text-slate-400 max-w-2xl mx-auto text-lg leading-relaxed">
              A complete AI-powered ecosystem — from raw experience to landing your dream offer.
              Every tool built with one goal: getting you hired faster.
            </p>
          </motion.div>

          {/* Feature Grid */}
          <motion.div
            variants={containerVariants}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.1 }}
            className="grid md:grid-cols-2 lg:grid-cols-3 gap-6"
          >
            {features.map(({ icon: Icon, color, glow, title, desc }) => (
              <motion.div
                key={title}
                variants={itemVariants}
                whileHover={{ y: -4, scale: 1.02 }}
                className="glass-card glass-hover rounded-2xl p-7 border border-white/10 group cursor-default"
              >
                <div
                  className={`w-14 h-14 rounded-2xl bg-gradient-to-br ${color} flex items-center justify-center mb-5 shadow-lg ${glow} group-hover:scale-110 transition-transform duration-300`}
                >
                  <Icon className="w-7 h-7 text-white" />
                </div>
                <h3 className="text-lg font-bold text-white mb-3">{title}</h3>
                <p className="text-slate-400 text-sm leading-relaxed">{desc}</p>
              </motion.div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════════════════════
          5. PRICING SECTION
      ═══════════════════════════════════════════════════════════════════ */}
      <section id="pricing" className="py-24 relative">
        {/* Background Blob */}
        <div className="hero-blob top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[800px] h-[500px] bg-indigo-500/10 rounded-full" />

        <div className="max-w-7xl mx-auto px-6 relative">
          {/* Section Header */}
          <motion.div
            variants={fadeUp}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.2 }}
            className="text-center mb-12"
          >
            <span className="badge-indigo inline-block mb-4 text-xs font-semibold uppercase tracking-widest px-4 py-1.5 rounded-full">
              Pricing
            </span>
            <h2 className="text-4xl xl:text-5xl font-extrabold mb-5">
              Simple,{' '}
              <span className="gradient-text">Transparent Pricing</span>
            </h2>
            <p className="text-slate-400 max-w-xl mx-auto text-lg mb-8">
              Start free, scale as you grow. No hidden fees. Cancel anytime.
            </p>

            {/* Annual Toggle */}
            <div className="flex items-center justify-center gap-4">
              <span className={`text-sm font-medium ${!isAnnual ? 'text-white' : 'text-slate-400'}`}>
                Monthly
              </span>
              <button
                onClick={() => setIsAnnual(!isAnnual)}
                className={`relative w-14 h-7 rounded-full transition-all duration-300 ${
                  isAnnual
                    ? 'bg-gradient-to-r from-indigo-500 to-purple-600'
                    : 'bg-slate-700'
                }`}
                aria-label="Toggle annual billing"
              >
                <div
                  className={`absolute top-1 left-1 w-5 h-5 bg-white rounded-full shadow-md transition-all duration-300 ${
                    isAnnual ? 'translate-x-7' : 'translate-x-0'
                  }`}
                />
              </button>
              <div className="flex items-center gap-2">
                <span className={`text-sm font-medium ${isAnnual ? 'text-white' : 'text-slate-400'}`}>
                  Annual
                </span>
                {isAnnual && (
                  <motion.span
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    className="badge-emerald text-xs font-bold px-2 py-0.5 rounded-full"
                  >
                    20% off
                  </motion.span>
                )}
              </div>
            </div>
          </motion.div>

          {/* Pricing Cards */}
          <motion.div
            variants={containerVariants}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.1 }}
            className="grid md:grid-cols-3 gap-8 items-start"
          >
            {plans.map((plan) => (
              <motion.div
                key={plan.name}
                variants={itemVariants}
                whileHover={{ y: -6 }}
                className={`pricing-card rounded-3xl p-8 border relative overflow-hidden ${
                  plan.featured
                    ? 'border-indigo-500/50 shadow-2xl shadow-indigo-500/20 scale-105'
                    : 'border-white/10'
                }`}
              >
                {/* Featured Glow */}
                {plan.featured && (
                  <div className="absolute inset-0 bg-gradient-to-br from-indigo-500/10 to-purple-600/5 pointer-events-none" />
                )}

                {/* Badge */}
                {plan.badge && (
                  <div
                    className={`absolute top-5 right-5 text-xs font-bold px-3 py-1 rounded-full bg-gradient-to-r ${plan.color} text-white shadow-lg`}
                  >
                    {plan.badge}
                  </div>
                )}

                {/* Plan Name */}
                <div
                  className={`inline-flex items-center gap-2 text-sm font-semibold bg-gradient-to-r ${plan.color} bg-clip-text text-transparent mb-4`}
                >
                  {plan.name}
                </div>

                {/* Price */}
                <div className="mb-6">
                  <div className="flex items-end gap-1">
                    <span className="text-5xl font-extrabold text-white">
                      ${isAnnual ? plan.annualPrice : plan.monthlyPrice}
                    </span>
                    {plan.monthlyPrice > 0 && (
                      <span className="text-slate-400 text-sm pb-2">/mo</span>
                    )}
                  </div>
                  {isAnnual && plan.monthlyPrice > 0 && (
                    <p className="text-xs text-slate-500 mt-1">
                      Billed annually (${plan.annualPrice * 12}/yr)
                    </p>
                  )}
                </div>

                {/* Feature List */}
                <ul className="space-y-3 mb-8">
                  {plan.features.map(({ label, included }) => (
                    <li key={label} className="flex items-center gap-3 text-sm">
                      {included ? (
                        <CheckCircle className="w-4 h-4 text-emerald-400 flex-shrink-0" />
                      ) : (
                        <X className="w-4 h-4 text-slate-600 flex-shrink-0" />
                      )}
                      <span className={included ? 'text-slate-200' : 'text-slate-500'}>
                        {label}
                      </span>
                    </li>
                  ))}
                </ul>

                {/* CTA */}
                <Link
                  to="/register"
                  className={`block w-full text-center font-bold py-3.5 rounded-2xl transition-all duration-300 hover:scale-105 ${
                    plan.featured
                      ? `bg-gradient-to-r ${plan.color} text-white shadow-xl hover:shadow-2xl hover:shadow-indigo-500/30`
                      : 'border border-white/20 hover:bg-white/10 text-slate-200'
                  }`}
                >
                  {plan.monthlyPrice === 0 ? 'Start Free' : 'Get Started'}
                </Link>
              </motion.div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════════════════════
          6. TESTIMONIALS SECTION
      ═══════════════════════════════════════════════════════════════════ */}
      <section id="testimonials" className="py-24 relative">
        <div className="max-w-7xl mx-auto px-6">
          <motion.div
            variants={fadeUp}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.2 }}
            className="text-center mb-16"
          >
            <span className="badge-indigo inline-block mb-4 text-xs font-semibold uppercase tracking-widest px-4 py-1.5 rounded-full">
              Success Stories
            </span>
            <h2 className="text-4xl xl:text-5xl font-extrabold mb-5">
              Loved by{' '}
              <span className="gradient-text">50,000+ Professionals</span>
            </h2>
            <p className="text-slate-400 max-w-xl mx-auto text-lg">
              Join thousands of professionals who landed their dream jobs with ResumeAI.
            </p>
          </motion.div>

          <motion.div
            variants={containerVariants}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.1 }}
            className="grid md:grid-cols-3 gap-8"
          >
            {testimonials.map(({ quote, name, title, initials, gradient }) => (
              <motion.div
                key={name}
                variants={itemVariants}
                whileHover={{ y: -6, scale: 1.02 }}
                className="glass-card rounded-2xl p-8 border border-white/10 flex flex-col gap-5"
              >
                {/* Stars */}
                <div className="flex gap-1">
                  {[...Array(5)].map((_, i) => (
                    <Star
                      key={i}
                      className="w-4 h-4 text-yellow-400 fill-yellow-400"
                    />
                  ))}
                </div>

                {/* Quote */}
                <p className="text-slate-300 text-sm leading-relaxed flex-1">
                  "{quote}"
                </p>

                {/* Author */}
                <div className="flex items-center gap-3 pt-4 border-t border-white/10">
                  <div
                    className={`w-11 h-11 rounded-full bg-gradient-to-br ${gradient} flex items-center justify-center text-sm font-bold text-white shadow-lg`}
                  >
                    {initials}
                  </div>
                  <div>
                    <div className="text-sm font-semibold text-white">{name}</div>
                    <div className="text-xs text-slate-400">{title}</div>
                  </div>
                </div>
              </motion.div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════════════════════
          7. FAQ ACCORDION
      ═══════════════════════════════════════════════════════════════════ */}
      <section id="faq" className="py-24 relative">
        <div className="max-w-3xl mx-auto px-6">
          <motion.div
            variants={fadeUp}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.2 }}
            className="text-center mb-16"
          >
            <span className="badge-emerald inline-block mb-4 text-xs font-semibold uppercase tracking-widest px-4 py-1.5 rounded-full">
              FAQ
            </span>
            <h2 className="text-4xl xl:text-5xl font-extrabold mb-5">
              Got{' '}
              <span className="gradient-text">Questions?</span>
            </h2>
            <p className="text-slate-400 text-lg">
              Everything you need to know about ResumeAI.
            </p>
          </motion.div>

          <motion.div
            variants={containerVariants}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.1 }}
            className="flex flex-col gap-3"
          >
            {faqs.map(({ q, a }, i) => (
              <motion.div
                key={i}
                variants={itemVariants}
                className={`accordion-item ${openFaq === i ? 'open' : ''}`}
              >
                <button
                  className="accordion-trigger w-full text-left flex items-center justify-between gap-4 p-5 font-semibold text-slate-100 hover:text-white transition-colors"
                  onClick={() => setOpenFaq(openFaq === i ? null : i)}
                  aria-expanded={openFaq === i}
                >
                  <span>{q}</span>
                  <ChevronDown
                    className={`accordion-chevron w-5 h-5 text-indigo-400 flex-shrink-0 transition-transform duration-300 ${
                      openFaq === i ? 'rotate-180' : ''
                    }`}
                  />
                </button>

                <div className={`accordion-body ${openFaq === i ? 'open' : ''}`}>
                  <div className="accordion-body-inner px-5 pb-5 text-slate-400 text-sm leading-relaxed">
                    {a}
                  </div>
                </div>
              </motion.div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════════════════════
          8. TRUST BADGES
      ═══════════════════════════════════════════════════════════════════ */}
      <section id="trust" className="py-16 border-y border-white/10">
        <div className="max-w-5xl mx-auto px-6">
          <motion.p
            variants={fadeUp}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true }}
            className="text-center text-xs font-semibold uppercase tracking-widest text-slate-500 mb-8"
          >
            Security & Compliance
          </motion.p>
          <motion.div
            variants={containerVariants}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.2 }}
            className="flex flex-wrap items-center justify-center gap-4"
          >
            {trustBadges.map(({ label }) => (
              <motion.div
                key={label}
                variants={itemVariants}
                whileHover={{ scale: 1.05, y: -2 }}
                className="trust-badge flex items-center gap-2.5 glass-card border border-white/10 rounded-2xl px-5 py-3 cursor-default group"
              >
                <Shield className="w-4 h-4 text-emerald-400 group-hover:text-emerald-300 transition-colors" />
                <span className="text-sm font-semibold text-slate-300 group-hover:text-white transition-colors">
                  {label}
                </span>
              </motion.div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════════════════════
          9. CTA SECTION
      ═══════════════════════════════════════════════════════════════════ */}
      <section id="cta" className="py-32 relative overflow-hidden">
        {/* Background */}
        <div className="hero-blob top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[700px] h-[400px] bg-indigo-500/15 rounded-full" />
        <div className="hero-blob top-1/2 -translate-y-1/2 right-20 w-64 h-64 bg-purple-500/15 rounded-full" />

        <div className="max-w-4xl mx-auto px-6 text-center relative">
          <motion.div
            variants={containerVariants}
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.3 }}
            className="flex flex-col items-center gap-6"
          >
            <motion.div variants={itemVariants}>
              <span className="badge-indigo inline-flex items-center gap-2 text-sm px-4 py-1.5 rounded-full font-semibold">
                <Sparkles className="w-4 h-4" />
                Start Building Today — It's Free
              </span>
            </motion.div>

            <motion.h2
              variants={itemVariants}
              className="text-5xl xl:text-6xl font-extrabold leading-tight"
            >
              Ready to Land Your{' '}
              <span className="gradient-text">Dream Job?</span>
            </motion.h2>

            <motion.p
              variants={itemVariants}
              className="text-slate-400 text-xl max-w-2xl leading-relaxed"
            >
              Join 50,000+ professionals who used ResumeAI to craft ATS-winning resumes and secure
              offers at their target companies. No credit card required.
            </motion.p>

            <motion.div variants={itemVariants} className="flex flex-wrap gap-4 justify-center">
              <Link
                to="/register"
                className="group flex items-center gap-2 bg-gradient-to-r from-indigo-500 to-purple-600 hover:from-indigo-400 hover:to-purple-500 text-white font-bold px-9 py-4 rounded-2xl shadow-2xl shadow-indigo-500/40 hover:shadow-indigo-500/60 transition-all duration-300 hover:scale-105 text-lg"
              >
                Start Free Today
                <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
              </Link>
              <a
                href="#pricing"
                className="flex items-center gap-2 border border-white/25 hover:border-white/50 backdrop-blur-sm bg-white/5 hover:bg-white/10 text-white font-semibold px-9 py-4 rounded-2xl transition-all duration-300 hover:scale-105 text-lg"
              >
                View Pricing
              </a>
            </motion.div>

            <motion.p variants={itemVariants} className="text-slate-500 text-sm">
              No credit card required • Free forever plan • Cancel premium anytime
            </motion.p>
          </motion.div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════════════════════
          10. FOOTER
      ═══════════════════════════════════════════════════════════════════ */}
      <footer className="border-t border-white/10 py-16 glass-card">
        <div className="max-w-7xl mx-auto px-6">
          <div className="grid md:grid-cols-5 gap-10 mb-14">
            {/* Brand */}
            <div className="md:col-span-1">
              <Link to="/" className="flex items-center gap-2.5 mb-4 group">
                <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg group-hover:scale-110 transition-transform">
                  <Sparkles className="w-5 h-5 text-white" />
                </div>
                <span className="text-xl font-bold">
                  Resume<span className="gradient-text">AI</span>
                </span>
              </Link>
              <p className="text-slate-500 text-sm leading-relaxed">
                The AI-powered resume builder that gets you hired faster.
              </p>
            </div>

            {/* Product */}
            <div>
              <h4 className="text-sm font-semibold text-white mb-4 uppercase tracking-wider">
                Product
              </h4>
              <ul className="space-y-2.5">
                {['Features', 'Templates', 'ATS Checker', 'AI Writing', 'Pricing'].map((item) => (
                  <li key={item}>
                    <a
                      href="#"
                      className="text-sm text-slate-500 hover:text-slate-200 transition-colors"
                    >
                      {item}
                    </a>
                  </li>
                ))}
              </ul>
            </div>

            {/* Company */}
            <div>
              <h4 className="text-sm font-semibold text-white mb-4 uppercase tracking-wider">
                Company
              </h4>
              <ul className="space-y-2.5">
                {['About', 'Blog', 'Careers', 'Press', 'Contact'].map((item) => (
                  <li key={item}>
                    <a
                      href="#"
                      className="text-sm text-slate-500 hover:text-slate-200 transition-colors"
                    >
                      {item}
                    </a>
                  </li>
                ))}
              </ul>
            </div>

            {/* Legal */}
            <div>
              <h4 className="text-sm font-semibold text-white mb-4 uppercase tracking-wider">
                Legal
              </h4>
              <ul className="space-y-2.5">
                {['Privacy Policy', 'Terms of Service', 'Cookie Policy', 'GDPR', 'Security'].map(
                  (item) => (
                    <li key={item}>
                      <a
                        href="#"
                        className="text-sm text-slate-500 hover:text-slate-200 transition-colors"
                      >
                        {item}
                      </a>
                    </li>
                  )
                )}
              </ul>
            </div>

            {/* Social */}
            <div>
              <h4 className="text-sm font-semibold text-white mb-4 uppercase tracking-wider">
                Social
              </h4>
              <ul className="space-y-2.5">
                {['Twitter / X', 'LinkedIn', 'GitHub', 'YouTube', 'Discord'].map((item) => (
                  <li key={item}>
                    <a
                      href="#"
                      className="text-sm text-slate-500 hover:text-slate-200 transition-colors"
                    >
                      {item}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Bottom Bar */}
          <div className="border-t border-white/10 pt-8 flex flex-col md:flex-row items-center justify-between gap-4">
            <p className="text-slate-600 text-sm">
              © {new Date().getFullYear()} ResumeAI. All rights reserved. Made with ❤️ for job seekers everywhere.
            </p>
            <div className="flex items-center gap-6">
              <a href="#" className="text-slate-600 hover:text-slate-300 text-sm transition-colors">
                Privacy
              </a>
              <a href="#" className="text-slate-600 hover:text-slate-300 text-sm transition-colors">
                Terms
              </a>
              <a href="#" className="text-slate-600 hover:text-slate-300 text-sm transition-colors">
                Sitemap
              </a>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
