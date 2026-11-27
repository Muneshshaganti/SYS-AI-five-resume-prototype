import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  Check,
  X,
  Zap,
  Shield,
  Star,
  ChevronDown,
  HelpCircle,
  Crown,
  Sparkles,
} from 'lucide-react'
import Navbar from '../../components/layout/Navbar.tsx'

// ─── Animation Variants ───────────────────────────────────────────────────────

const fadeUp = {
  hidden: { opacity: 0, y: 40 },
  visible: (i: number = 0) => ({
    opacity: 1,
    y: 0,
    transition: { duration: 0.6, ease: 'easeOut', delay: i * 0.12 },
  }),
}

const fadeIn = {
  hidden: { opacity: 0 },
  visible: { opacity: 1, transition: { duration: 0.5 } },
}

// ─── Feature Row Helper ────────────────────────────────────────────────────────

function FeatureRow({
  label,
  free,
  pro,
  enterprise,
}: {
  label: string
  free: React.ReactNode
  pro: React.ReactNode
  enterprise: React.ReactNode
}) {
  return (
    <tr className="comparison-row">
      <td className="comparison-label">{label}</td>
      <td className="comparison-cell">{free}</td>
      <td className="comparison-cell comparison-cell--pro">{pro}</td>
      <td className="comparison-cell">{enterprise}</td>
    </tr>
  )
}

const Yes = () => (
  <span className="check-yes">
    <Check size={18} strokeWidth={2.5} />
  </span>
)

const No = () => (
  <span className="check-no">
    <X size={18} strokeWidth={2.5} />
  </span>
)

const Val = ({ children }: { children: React.ReactNode }) => (
  <span className="comparison-val">{children}</span>
)

// ─── FAQ Data ─────────────────────────────────────────────────────────────────

const faqs = [
  {
    q: 'Can I cancel anytime?',
    a: 'Absolutely. There are no long-term contracts or lock-ins. You can cancel your subscription at any time directly from your account settings. If you cancel, you\'ll retain access until the end of your current billing period — no hidden fees, no questions asked.',
  },
  {
    q: 'Do you offer student discounts?',
    a: 'Yes! We love supporting students on their job-search journey. Verify your enrollment with a valid .edu email address and receive 30% off any paid plan. The discount is applied automatically and renews as long as your student status is verified.',
  },
  {
    q: 'What payment methods do you accept?',
    a: 'We accept all major credit and debit cards (Visa, Mastercard, American Express, Discover), PayPal, and Apple Pay. All transactions are processed securely through Stripe. We never store your raw card details on our servers.',
  },
  {
    q: 'Is there a free trial for the Pro plan?',
    a: 'Yes! Every new account gets a 14-day free trial of the Pro plan — no credit card required. You get full access to every Pro feature so you can experience the AI-powered tools before committing. After the trial, choose any plan that fits you.',
  },
  {
    q: 'Can I upgrade or downgrade my plan?',
    a: 'You can switch plans at any time. Upgrades take effect immediately and are prorated so you only pay for what you use. Downgrades take effect at the start of your next billing cycle. Your data and resumes are always preserved regardless of plan.',
  },
]

// ─── Testimonials Data ────────────────────────────────────────────────────────

const testimonials = [
  {
    quote: 'The Pro plan paid for itself after one interview. Landed a $120k offer within 3 weeks!',
    name: 'Marcus T.',
    role: 'Senior Software Engineer',
    avatar: 'MT',
  },
  {
    quote: 'I tried every resume tool out there. ResumeAI\'s pricing is unbeatable for what you get.',
    name: 'Priya K.',
    role: 'Product Manager @ Meta',
    avatar: 'PK',
  },
  {
    quote: 'The free plan alone is better than most paid tools. Upgraded to Pro and never looked back.',
    name: 'Jordan L.',
    role: 'UX Designer',
    avatar: 'JL',
  },
]

// ─── Main Component ───────────────────────────────────────────────────────────

export default function Pricing() {
  const [isAnnual, setIsAnnual] = useState(false)
  const [openFaq, setOpenFaq] = useState<number | null>(null)

  const proPrice = isAnnual ? 15 : 19
  const enterprisePrice = isAnnual ? 39 : 49

  return (
    <div className="pricing-page gradient-bg-radial">
      <Navbar />

      {/* ── HERO ─────────────────────────────────────────────────────────── */}
      <section className="pricing-hero">
        <motion.div
          className="pricing-hero__inner"
          initial="hidden"
          animate="visible"
          variants={fadeIn}
        >
          <motion.div variants={fadeUp} custom={0}>
            <span className="pricing-eyebrow">
              <Sparkles size={14} />
              Pricing
            </span>
          </motion.div>

          <motion.h1 className="pricing-hero__title gradient-text" variants={fadeUp} custom={1}>
            Simple, Transparent Pricing
          </motion.h1>

          <motion.p className="pricing-hero__sub" variants={fadeUp} custom={2}>
            Start free, upgrade when you're ready. No hidden fees, no surprise charges — ever.
          </motion.p>

          {/* Annual / Monthly Toggle */}
          <motion.div className="billing-toggle" variants={fadeUp} custom={3}>
            <span className={`billing-toggle__label ${!isAnnual ? 'billing-toggle__label--active' : ''}`}>
              Monthly
            </span>

            <button
              id="billing-toggle-btn"
              className={`billing-toggle__track ${isAnnual ? 'billing-toggle__track--annual' : ''}`}
              onClick={() => setIsAnnual(!isAnnual)}
              aria-pressed={isAnnual}
              aria-label="Toggle annual billing"
            >
              <span className="billing-toggle__thumb" />
            </button>

            <span className={`billing-toggle__label ${isAnnual ? 'billing-toggle__label--active' : ''}`}>
              Annual
            </span>

            <span className="billing-toggle__badge">
              20% OFF
            </span>
          </motion.div>
        </motion.div>
      </section>

      {/* ── PRICING CARDS ─────────────────────────────────────────────────── */}
      <section className="pricing-cards-section">
        <div className="pricing-cards-grid">

          {/* FREE */}
          <motion.div
            className="pricing-card"
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.2 }}
            variants={fadeUp}
            custom={0}
          >
            <div className="pricing-card__icon pricing-card__icon--slate">
              <Shield size={24} />
            </div>
            <h3 className="pricing-card__name">Free</h3>
            <div className="pricing-card__price-row">
              <span className="pricing-card__currency">$</span>
              <span className="pricing-card__amount">0</span>
              <span className="pricing-card__period">/month</span>
            </div>
            <p className="pricing-card__subtitle">Get started, no credit card required</p>

            <ul className="pricing-card__features">
              {[
                { yes: true,  label: '2 Active Resumes' },
                { yes: true,  label: '5 Basic Templates' },
                { yes: true,  label: 'ATS Score Check (3/month)' },
                { yes: true,  label: 'PDF Export' },
                { yes: false, label: 'AI Bullet Rewriter' },
                { yes: false, label: 'Cover Letter Generator' },
                { yes: false, label: 'Unlimited Templates' },
                { yes: false, label: 'Priority Support' },
              ].map((f) => (
                <li key={f.label} className={`pricing-feature ${f.yes ? '' : 'pricing-feature--no'}`}>
                  {f.yes ? (
                    <Check size={16} className="pricing-feature__icon pricing-feature__icon--yes" />
                  ) : (
                    <X size={16} className="pricing-feature__icon pricing-feature__icon--no" />
                  )}
                  {f.label}
                </li>
              ))}
            </ul>

            <Link id="free-plan-cta" to="/register" className="btn btn--outline btn--full">
              Get Started Free
            </Link>
          </motion.div>

          {/* PRO — FEATURED */}
          <motion.div
            className="pricing-card featured"
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.2 }}
            variants={fadeUp}
            custom={1}
          >
            <div className="pricing-card__popular-badge">
              <Star size={12} fill="currentColor" /> Most Popular
            </div>

            <div className="pricing-card__icon pricing-card__icon--indigo">
              <Zap size={24} />
            </div>
            <h3 className="pricing-card__name">Pro</h3>
            <div className="pricing-card__price-row">
              <span className="pricing-card__currency">$</span>
              <motion.span
                key={proPrice}
                className="pricing-card__amount"
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3 }}
              >
                {proPrice}
              </motion.span>
              <span className="pricing-card__period">/month</span>
            </div>
            {isAnnual && (
              <motion.span
                className="pricing-card__savings-badge"
                initial={{ opacity: 0, scale: 0.8 }}
                animate={{ opacity: 1, scale: 1 }}
              >
                Save $48/year
              </motion.span>
            )}
            <p className="pricing-card__subtitle">For serious job seekers</p>

            <ul className="pricing-card__features">
              {[
                'Unlimited Resumes',
                '50+ Premium Templates',
                'Unlimited ATS Checks',
                'AI Bullet Rewriter',
                'Cover Letter Generator',
                'JD Matcher',
                'PDF + DOCX Export',
                'Priority Support',
              ].map((f) => (
                <li key={f} className="pricing-feature">
                  <Check size={16} className="pricing-feature__icon pricing-feature__icon--yes" />
                  {f}
                </li>
              ))}
            </ul>

            <Link id="pro-plan-cta" to="/register" className="btn btn--gradient btn--full">
              Start Pro Trial
            </Link>
          </motion.div>

          {/* ENTERPRISE */}
          <motion.div
            className="pricing-card"
            initial="hidden"
            whileInView="visible"
            viewport={{ once: true, amount: 0.2 }}
            variants={fadeUp}
            custom={2}
          >
            <div className="pricing-card__icon pricing-card__icon--purple">
              <Crown size={24} />
            </div>
            <h3 className="pricing-card__name">Enterprise</h3>
            <div className="pricing-card__price-row">
              <span className="pricing-card__currency">$</span>
              <motion.span
                key={enterprisePrice}
                className="pricing-card__amount"
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3 }}
              >
                {enterprisePrice}
              </motion.span>
              <span className="pricing-card__period">/month</span>
            </div>
            <p className="pricing-card__subtitle">For teams & organizations</p>

            <ul className="pricing-card__features">
              {[
                'Everything in Pro',
                'Team Workspace (10 seats)',
                'Custom Branding',
                'API Access',
                'SSO / SAML',
                'Dedicated Support',
                'Analytics Dashboard',
                'SLA Guarantee',
              ].map((f) => (
                <li key={f} className="pricing-feature">
                  <Check size={16} className="pricing-feature__icon pricing-feature__icon--yes" />
                  {f}
                </li>
              ))}
            </ul>

            <a
              id="enterprise-plan-cta"
              href="mailto:sales@resumeai.com"
              className="btn btn--outline btn--full"
            >
              Contact Sales
            </a>
          </motion.div>
        </div>
      </section>

      {/* ── FEATURE COMPARISON TABLE ───────────────────────────────────────── */}
      <section className="comparison-section">
        <motion.div
          className="section-header"
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, amount: 0.3 }}
          variants={fadeUp}
        >
          <h2 className="section-title">Full Feature Comparison</h2>
          <p className="section-sub">Everything you need to make the right choice.</p>
        </motion.div>

        <motion.div
          className="comparison-wrapper"
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, amount: 0.15 }}
          variants={fadeUp}
          custom={1}
        >
          <table className="comparison-table">
            <thead>
              <tr>
                <th className="comparison-th comparison-th--feature">Feature</th>
                <th className="comparison-th">Free</th>
                <th className="comparison-th comparison-th--pro">Pro</th>
                <th className="comparison-th">Enterprise</th>
              </tr>
            </thead>
            <tbody>
              <FeatureRow
                label="AI Rewrites"
                free={<No />}
                pro={<Yes />}
                enterprise={<Yes />}
              />
              <FeatureRow
                label="Templates"
                free={<Val>5 Basic</Val>}
                pro={<Val>50+ Premium</Val>}
                enterprise={<Val>50+ + Custom</Val>}
              />
              <FeatureRow
                label="Active Resumes"
                free={<Val>2</Val>}
                pro={<Val>Unlimited</Val>}
                enterprise={<Val>Unlimited</Val>}
              />
              <FeatureRow
                label="ATS Checks"
                free={<Val>3 / month</Val>}
                pro={<Val>Unlimited</Val>}
                enterprise={<Val>Unlimited</Val>}
              />
              <FeatureRow
                label="Export Formats"
                free={<Val>PDF</Val>}
                pro={<Val>PDF + DOCX</Val>}
                enterprise={<Val>PDF, DOCX, JSON</Val>}
              />
              <FeatureRow
                label="Cover Letters"
                free={<No />}
                pro={<Yes />}
                enterprise={<Yes />}
              />
              <FeatureRow
                label="API Access"
                free={<No />}
                pro={<No />}
                enterprise={<Yes />}
              />
              <FeatureRow
                label="Support"
                free={<Val>Community</Val>}
                pro={<Val>Priority Email</Val>}
                enterprise={<Val>Dedicated CSM</Val>}
              />
            </tbody>
          </table>
        </motion.div>
      </section>

      {/* ── FAQ ───────────────────────────────────────────────────────────── */}
      <section className="faq-section">
        <motion.div
          className="section-header"
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, amount: 0.3 }}
          variants={fadeUp}
        >
          <span className="section-eyebrow">
            <HelpCircle size={14} /> FAQ
          </span>
          <h2 className="section-title">Frequently Asked Questions</h2>
        </motion.div>

        <div className="faq-list">
          {faqs.map((faq, i) => {
            const isOpen = openFaq === i
            return (
              <motion.div
                key={i}
                className={`accordion-item ${isOpen ? 'open' : ''}`}
                initial="hidden"
                whileInView="visible"
                viewport={{ once: true, amount: 0.2 }}
                variants={fadeUp}
                custom={i * 0.1}
              >
                <button
                  id={`faq-btn-${i}`}
                  className="accordion-trigger"
                  onClick={() => setOpenFaq(isOpen ? null : i)}
                  aria-expanded={isOpen}
                >
                  <span>{faq.q}</span>
                  <ChevronDown
                    size={20}
                    className={`accordion-chevron ${isOpen ? 'accordion-chevron--open' : ''}`}
                  />
                </button>
                <div className={`accordion-body ${isOpen ? 'accordion-body--open' : ''}`}>
                  <p>{faq.a}</p>
                </div>
              </motion.div>
            )
          })}
        </div>
      </section>

      {/* ── TESTIMONIALS ──────────────────────────────────────────────────── */}
      <section className="testimonials-section">
        <motion.div
          className="section-header"
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, amount: 0.3 }}
          variants={fadeUp}
        >
          <h2 className="section-title">Loved by Job Seekers</h2>
        </motion.div>

        <div className="testimonials-row">
          {testimonials.map((t, i) => (
            <motion.div
              key={i}
              className="testimonial-card"
              initial="hidden"
              whileInView="visible"
              viewport={{ once: true, amount: 0.2 }}
              variants={fadeUp}
              custom={i}
            >
              <div className="testimonial-stars">
                {[...Array(5)].map((_, s) => (
                  <Star key={s} size={14} fill="#f59e0b" color="#f59e0b" />
                ))}
              </div>
              <p className="testimonial-quote">"{t.quote}"</p>
              <div className="testimonial-author">
                <div className="testimonial-avatar">{t.avatar}</div>
                <div>
                  <div className="testimonial-name">{t.name}</div>
                  <div className="testimonial-role">{t.role}</div>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      </section>

      {/* ── CTA SECTION ───────────────────────────────────────────────────── */}
      <section className="pricing-cta-section">
        <motion.div
          className="pricing-cta-inner"
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, amount: 0.3 }}
          variants={fadeUp}
        >
          <Sparkles size={32} className="pricing-cta-sparkle" />
          <h2 className="pricing-cta-title">Start Building for Free Today</h2>
          <p className="pricing-cta-sub">
            No credit card required&nbsp;•&nbsp;Upgrade anytime&nbsp;•&nbsp;Cancel anytime
          </p>
          <Link id="pricing-bottom-cta" to="/register" className="btn btn--gradient btn--lg">
            Create Your Free Account
          </Link>
        </motion.div>
      </section>

      {/* ── INLINE STYLES ─────────────────────────────────────────────────── */}
      <style>{`
        /* ── Page Shell ───────────────────────────────────── */
        .pricing-page {
          min-height: 100vh;
          color: #f1f5f9;
          font-family: 'Inter', 'Outfit', system-ui, sans-serif;
          overflow-x: hidden;
        }

        /* ── Gradient Background ──────────────────────────── */
        .gradient-bg-radial {
          background:
            radial-gradient(ellipse 80% 60% at 50% -10%, rgba(99,102,241,0.18) 0%, transparent 70%),
            radial-gradient(ellipse 60% 40% at 80% 60%, rgba(168,85,247,0.10) 0%, transparent 60%),
            #0a0d1a;
        }

        /* ── Gradient Text ────────────────────────────────── */
        .gradient-text {
          background: linear-gradient(135deg, #818cf8 0%, #a78bfa 50%, #f472b6 100%);
          -webkit-background-clip: text;
          -webkit-text-fill-color: transparent;
          background-clip: text;
        }

        /* ── Hero ─────────────────────────────────────────── */
        .pricing-hero {
          padding: 6rem 1.5rem 3rem;
          text-align: center;
        }
        .pricing-hero__inner {
          max-width: 700px;
          margin: 0 auto;
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 1.25rem;
        }
        .pricing-eyebrow {
          display: inline-flex;
          align-items: center;
          gap: 0.4rem;
          font-size: 0.75rem;
          font-weight: 600;
          letter-spacing: 0.15em;
          text-transform: uppercase;
          color: #818cf8;
          background: rgba(99,102,241,0.12);
          border: 1px solid rgba(99,102,241,0.3);
          padding: 0.35rem 0.9rem;
          border-radius: 999px;
        }
        .pricing-hero__title {
          font-size: clamp(2.25rem, 5vw, 3.5rem);
          font-weight: 800;
          line-height: 1.15;
          margin: 0;
        }
        .pricing-hero__sub {
          font-size: 1.1rem;
          color: #94a3b8;
          max-width: 540px;
          line-height: 1.7;
          margin: 0;
        }

        /* ── Billing Toggle ───────────────────────────────── */
        .billing-toggle {
          display: inline-flex;
          align-items: center;
          gap: 0.75rem;
          background: rgba(255,255,255,0.04);
          border: 1px solid rgba(255,255,255,0.08);
          padding: 0.5rem 1rem;
          border-radius: 999px;
        }
        .billing-toggle__label {
          font-size: 0.9rem;
          font-weight: 500;
          color: #64748b;
          transition: color 0.2s;
          user-select: none;
        }
        .billing-toggle__label--active {
          color: #f1f5f9;
        }
        .billing-toggle__track {
          position: relative;
          width: 46px;
          height: 26px;
          border-radius: 999px;
          background: rgba(99,102,241,0.25);
          border: 1px solid rgba(99,102,241,0.4);
          cursor: pointer;
          transition: background 0.25s, border-color 0.25s;
          flex-shrink: 0;
        }
        .billing-toggle__track--annual {
          background: linear-gradient(135deg, #6366f1, #8b5cf6);
          border-color: transparent;
        }
        .billing-toggle__thumb {
          position: absolute;
          top: 3px;
          left: 3px;
          width: 18px;
          height: 18px;
          border-radius: 50%;
          background: #fff;
          transition: transform 0.25s cubic-bezier(.34,1.56,.64,1);
          box-shadow: 0 1px 4px rgba(0,0,0,0.4);
        }
        .billing-toggle__track--annual .billing-toggle__thumb {
          transform: translateX(20px);
        }
        .billing-toggle__badge {
          font-size: 0.7rem;
          font-weight: 700;
          letter-spacing: 0.08em;
          color: #4ade80;
          background: rgba(74,222,128,0.12);
          border: 1px solid rgba(74,222,128,0.3);
          padding: 0.2rem 0.55rem;
          border-radius: 999px;
        }

        /* ── Pricing Cards Grid ───────────────────────────── */
        .pricing-cards-section {
          padding: 2rem 1.5rem 5rem;
        }
        .pricing-cards-grid {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
          gap: 1.5rem;
          max-width: 1100px;
          margin: 0 auto;
          align-items: start;
        }

        /* ── Pricing Card ─────────────────────────────────── */
        .pricing-card {
          position: relative;
          background: rgba(255,255,255,0.03);
          border: 1px solid rgba(255,255,255,0.08);
          border-radius: 1.25rem;
          padding: 2rem 1.75rem;
          display: flex;
          flex-direction: column;
          gap: 1.25rem;
          transition: transform 0.3s ease, box-shadow 0.3s ease, border-color 0.3s ease;
        }
        .pricing-card:hover {
          transform: translateY(-4px);
          box-shadow: 0 24px 60px rgba(0,0,0,0.35);
          border-color: rgba(99,102,241,0.3);
        }
        .pricing-card.featured {
          background: linear-gradient(160deg, rgba(99,102,241,0.18) 0%, rgba(139,92,246,0.10) 100%);
          border-color: rgba(99,102,241,0.55);
          box-shadow: 0 0 0 1px rgba(99,102,241,0.4), 0 20px 60px rgba(99,102,241,0.15);
        }
        .pricing-card.featured:hover {
          box-shadow: 0 0 0 1px rgba(99,102,241,0.6), 0 28px 70px rgba(99,102,241,0.25);
        }

        /* Popular badge */
        .pricing-card__popular-badge {
          position: absolute;
          top: -14px;
          left: 50%;
          transform: translateX(-50%);
          display: inline-flex;
          align-items: center;
          gap: 0.35rem;
          font-size: 0.7rem;
          font-weight: 700;
          letter-spacing: 0.06em;
          white-space: nowrap;
          color: #fff;
          background: linear-gradient(135deg, #6366f1, #8b5cf6);
          padding: 0.3rem 0.9rem;
          border-radius: 999px;
          box-shadow: 0 4px 16px rgba(99,102,241,0.4);
        }

        /* Card Icon */
        .pricing-card__icon {
          width: 48px;
          height: 48px;
          border-radius: 12px;
          display: flex;
          align-items: center;
          justify-content: center;
        }
        .pricing-card__icon--slate {
          background: rgba(148,163,184,0.12);
          color: #94a3b8;
          border: 1px solid rgba(148,163,184,0.2);
        }
        .pricing-card__icon--indigo {
          background: linear-gradient(135deg, rgba(99,102,241,0.3), rgba(139,92,246,0.3));
          color: #a5b4fc;
          border: 1px solid rgba(99,102,241,0.4);
        }
        .pricing-card__icon--purple {
          background: rgba(168,85,247,0.15);
          color: #c4b5fd;
          border: 1px solid rgba(168,85,247,0.3);
        }

        /* Card Name */
        .pricing-card__name {
          font-size: 1.35rem;
          font-weight: 700;
          color: #f1f5f9;
          margin: 0;
        }

        /* Price */
        .pricing-card__price-row {
          display: flex;
          align-items: flex-end;
          gap: 0.15rem;
          line-height: 1;
        }
        .pricing-card__currency {
          font-size: 1.5rem;
          font-weight: 700;
          color: #94a3b8;
          align-self: flex-start;
          margin-top: 0.35rem;
        }
        .pricing-card__amount {
          font-size: 3.5rem;
          font-weight: 800;
          color: #f1f5f9;
          letter-spacing: -0.03em;
        }
        .pricing-card__period {
          font-size: 1rem;
          color: #64748b;
          margin-bottom: 0.5rem;
        }

        /* Savings badge */
        .pricing-card__savings-badge {
          display: inline-block;
          font-size: 0.75rem;
          font-weight: 600;
          color: #4ade80;
          background: rgba(74,222,128,0.12);
          border: 1px solid rgba(74,222,128,0.25);
          padding: 0.25rem 0.65rem;
          border-radius: 999px;
        }

        /* Subtitle */
        .pricing-card__subtitle {
          font-size: 0.9rem;
          color: #64748b;
          margin: 0;
        }

        /* Features List */
        .pricing-card__features {
          list-style: none;
          padding: 0;
          margin: 0;
          display: flex;
          flex-direction: column;
          gap: 0.6rem;
          flex: 1;
        }
        .pricing-feature {
          display: flex;
          align-items: center;
          gap: 0.6rem;
          font-size: 0.9rem;
          color: #cbd5e1;
        }
        .pricing-feature--no {
          color: #475569;
        }
        .pricing-feature__icon--yes {
          color: #4ade80;
          flex-shrink: 0;
        }
        .pricing-feature__icon--no {
          color: #ef4444;
          flex-shrink: 0;
        }

        /* ── Buttons ──────────────────────────────────────── */
        .btn {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          gap: 0.5rem;
          font-size: 0.95rem;
          font-weight: 600;
          padding: 0.75rem 1.5rem;
          border-radius: 0.75rem;
          text-decoration: none;
          transition: all 0.2s ease;
          cursor: pointer;
          border: none;
        }
        .btn--full { width: 100%; }
        .btn--lg {
          font-size: 1.05rem;
          padding: 0.9rem 2.5rem;
        }
        .btn--gradient {
          background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
          color: #fff;
          box-shadow: 0 4px 20px rgba(99,102,241,0.35);
        }
        .btn--gradient:hover {
          transform: translateY(-2px);
          box-shadow: 0 8px 28px rgba(99,102,241,0.5);
          filter: brightness(1.1);
        }
        .btn--outline {
          background: transparent;
          color: #94a3b8;
          border: 1px solid rgba(255,255,255,0.12);
        }
        .btn--outline:hover {
          border-color: rgba(99,102,241,0.5);
          color: #a5b4fc;
          background: rgba(99,102,241,0.08);
          transform: translateY(-2px);
        }

        /* ── Section Common ───────────────────────────────── */
        .section-header {
          text-align: center;
          margin-bottom: 3rem;
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 0.75rem;
        }
        .section-eyebrow {
          display: inline-flex;
          align-items: center;
          gap: 0.4rem;
          font-size: 0.75rem;
          font-weight: 600;
          letter-spacing: 0.15em;
          text-transform: uppercase;
          color: #818cf8;
          background: rgba(99,102,241,0.1);
          border: 1px solid rgba(99,102,241,0.25);
          padding: 0.3rem 0.8rem;
          border-radius: 999px;
        }
        .section-title {
          font-size: clamp(1.75rem, 4vw, 2.75rem);
          font-weight: 800;
          color: #f1f5f9;
          margin: 0;
        }
        .section-sub {
          font-size: 1rem;
          color: #64748b;
          margin: 0;
        }

        /* ── Comparison Table ─────────────────────────────── */
        .comparison-section {
          padding: 4rem 1.5rem;
          max-width: 1100px;
          margin: 0 auto;
        }
        .comparison-wrapper {
          overflow-x: auto;
          border-radius: 1rem;
          border: 1px solid rgba(255,255,255,0.08);
        }
        .comparison-table {
          width: 100%;
          border-collapse: collapse;
          font-size: 0.9rem;
        }
        .comparison-th {
          padding: 1rem 1.25rem;
          text-align: center;
          font-weight: 700;
          font-size: 0.85rem;
          letter-spacing: 0.05em;
          text-transform: uppercase;
          color: #94a3b8;
          background: rgba(255,255,255,0.03);
          border-bottom: 1px solid rgba(255,255,255,0.08);
        }
        .comparison-th--feature {
          text-align: left;
          color: #64748b;
        }
        .comparison-th--pro {
          color: #a5b4fc;
          background: rgba(99,102,241,0.08);
        }
        .comparison-row:nth-child(even) td {
          background: rgba(255,255,255,0.02);
        }
        .comparison-row:hover td {
          background: rgba(99,102,241,0.06);
        }
        .comparison-label {
          padding: 0.9rem 1.25rem;
          color: #cbd5e1;
          font-weight: 500;
          white-space: nowrap;
        }
        .comparison-cell {
          padding: 0.9rem 1.25rem;
          text-align: center;
          border-left: 1px solid rgba(255,255,255,0.05);
        }
        .comparison-cell--pro {
          background: rgba(99,102,241,0.05);
        }
        .check-yes {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          color: #4ade80;
        }
        .check-no {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          color: #ef4444;
        }
        .comparison-val {
          color: #94a3b8;
          font-size: 0.85rem;
        }

        /* ── FAQ ──────────────────────────────────────────── */
        .faq-section {
          padding: 4rem 1.5rem 5rem;
          max-width: 800px;
          margin: 0 auto;
        }
        .faq-list {
          display: flex;
          flex-direction: column;
          gap: 0.75rem;
        }
        .accordion-item {
          background: rgba(255,255,255,0.03);
          border: 1px solid rgba(255,255,255,0.07);
          border-radius: 0.875rem;
          overflow: hidden;
          transition: border-color 0.25s;
        }
        .accordion-item.open {
          border-color: rgba(99,102,241,0.4);
          background: rgba(99,102,241,0.05);
        }
        .accordion-trigger {
          width: 100%;
          display: flex;
          align-items: center;
          justify-content: space-between;
          padding: 1.2rem 1.5rem;
          background: none;
          border: none;
          color: #e2e8f0;
          font-size: 1rem;
          font-weight: 600;
          text-align: left;
          cursor: pointer;
          gap: 1rem;
          transition: color 0.2s;
        }
        .accordion-trigger:hover {
          color: #a5b4fc;
        }
        .accordion-chevron {
          flex-shrink: 0;
          color: #64748b;
          transition: transform 0.3s cubic-bezier(.34,1.56,.64,1);
        }
        .accordion-chevron--open {
          transform: rotate(180deg);
          color: #818cf8;
        }
        .accordion-body {
          max-height: 0;
          overflow: hidden;
          transition: max-height 0.4s ease;
        }
        .accordion-body--open {
          max-height: 300px;
        }
        .accordion-body p {
          padding: 0 1.5rem 1.25rem;
          color: #94a3b8;
          font-size: 0.95rem;
          line-height: 1.75;
          margin: 0;
        }

        /* ── Testimonials ─────────────────────────────────── */
        .testimonials-section {
          padding: 2rem 1.5rem 5rem;
          max-width: 1100px;
          margin: 0 auto;
        }
        .testimonials-row {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
          gap: 1.25rem;
        }
        .testimonial-card {
          background: rgba(255,255,255,0.03);
          border: 1px solid rgba(255,255,255,0.07);
          border-radius: 1rem;
          padding: 1.75rem;
          display: flex;
          flex-direction: column;
          gap: 1rem;
          transition: border-color 0.25s, transform 0.25s;
        }
        .testimonial-card:hover {
          border-color: rgba(99,102,241,0.3);
          transform: translateY(-3px);
        }
        .testimonial-stars {
          display: flex;
          gap: 0.2rem;
        }
        .testimonial-quote {
          font-size: 0.95rem;
          color: #cbd5e1;
          line-height: 1.65;
          margin: 0;
          font-style: italic;
        }
        .testimonial-author {
          display: flex;
          align-items: center;
          gap: 0.75rem;
          margin-top: auto;
        }
        .testimonial-avatar {
          width: 40px;
          height: 40px;
          border-radius: 50%;
          background: linear-gradient(135deg, #6366f1, #8b5cf6);
          display: flex;
          align-items: center;
          justify-content: center;
          font-size: 0.75rem;
          font-weight: 700;
          color: #fff;
          flex-shrink: 0;
        }
        .testimonial-name {
          font-size: 0.9rem;
          font-weight: 600;
          color: #e2e8f0;
        }
        .testimonial-role {
          font-size: 0.8rem;
          color: #64748b;
        }

        /* ── CTA Section ──────────────────────────────────── */
        .pricing-cta-section {
          padding: 5rem 1.5rem 6rem;
        }
        .pricing-cta-inner {
          max-width: 640px;
          margin: 0 auto;
          text-align: center;
          background: linear-gradient(160deg, rgba(99,102,241,0.14) 0%, rgba(139,92,246,0.08) 100%);
          border: 1px solid rgba(99,102,241,0.3);
          border-radius: 1.5rem;
          padding: 4rem 2rem;
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 1.25rem;
          box-shadow: 0 0 80px rgba(99,102,241,0.1);
        }
        .pricing-cta-sparkle {
          color: #818cf8;
          filter: drop-shadow(0 0 8px rgba(129,140,248,0.6));
        }
        .pricing-cta-title {
          font-size: clamp(1.75rem, 4vw, 2.5rem);
          font-weight: 800;
          color: #f1f5f9;
          margin: 0;
        }
        .pricing-cta-sub {
          font-size: 0.95rem;
          color: #64748b;
          margin: 0;
        }

        /* ── Responsive ───────────────────────────────────── */
        @media (max-width: 768px) {
          .pricing-cards-grid {
            grid-template-columns: 1fr;
          }
          .pricing-cta-inner {
            padding: 3rem 1.5rem;
          }
          .comparison-table {
            min-width: 600px;
          }
        }
      `}</style>
    </div>
  )
}
