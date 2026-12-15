import React, { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import {
  Plus,
  X,
  ArrowRight,
  Mic,
  Workflow,
  Users,
  Sparkles,
  CheckCircle2,
  BarChart3,
  Bot,
  Briefcase,
  UserCheck,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import './LandingPage.css';

const FEATURE_CARDS = {
  'ai-interviews': {
    badge: 'Agent 6 · Real-Time Voice',
    title: 'Autonomous AI Voice Interviews',
    description:
      'Candidates complete structured technical and behavioral interviews via real-time browser speech synthesis and recognition. Every session is transcribed, scored against role rubrics, and gated by recruiter shortlisting.',
    highlights: [
      'Role-calibrated technical, behavioral, and gap-focused questions',
      'Zero downloads required — runs directly in Chrome or Edge',
      'Automatic 403 gating for concluded/rejected applications',
    ],
    ctaLabel: 'Open Candidate Portal',
    ctaPath: '/portal',
    secondaryLabel: 'Sign up as Candidate',
    secondaryPath: '/signup',
  },
  'smart-pipelines': {
    badge: 'LangGraph Multi-Agent Workflow',
    title: 'Smart Pipelines with Human Oversight',
    description:
      'Stateful LangGraph orchestration connects Resume Parsing, Matching, Screening, Question Generation, and Evaluation with explicit human-in-the-loop approval gates.',
    highlights: [
      'Checkpointed workflows with automatic retries and audit logs',
      'Visual Kanban pipeline with bulk actions and human overrides',
      'AI never autonomously finalizes hiring or rejection decisions',
    ],
    ctaLabel: 'Explore Pipeline',
    ctaPath: '/pipeline',
    secondaryLabel: 'Recruiter Login',
    secondaryPath: '/login',
  },
  'talent-network': {
    badge: 'Multi-Tenant SaaS Platform',
    title: 'TalentNode Talent Network',
    description:
      'A unified recruitment ecosystem connecting HR admins, recruiters, hiring managers, and candidates across isolated organization workspaces.',
    highlights: [
      'Role-based access control (HR Admin, Recruiter, Hiring Manager, Candidate)',
      'DB-grounded AI Recruitment Assistant for instant candidate discovery',
      'Self-service Candidate Portal with live status & resume screening',
    ],
    ctaLabel: 'Get Started Free',
    ctaPath: '/signup',
    secondaryLabel: 'Sign In',
    secondaryPath: '/login',
  },
  screening: {
    badge: 'Stage 01 · Resume Parsing & Matching',
    title: 'Explainable AI Screening',
    description:
      'Parses PDF, DOCX, and TXT resumes, detects duplicates via SHA-256 hashing, and scores candidates 0–100 against essential and preferred skills with transparent evidence.',
    highlights: [
      'Single and bulk resume uploads with security & size validation',
      'Explicit matched skills, skill gaps, and consistency flags',
      'Bias-conscious rubrics ignoring protected attributes',
    ],
    ctaLabel: 'Try Screening Pipeline',
    ctaPath: '/dashboard',
    secondaryLabel: 'Sign Up',
    secondaryPath: '/signup',
  },
  evaluation: {
    badge: 'Stage 02 · Speech & Rubric Analysis',
    title: 'Structured Interview Evaluation',
    description:
      'Combines AI speech transcript evaluation with human interviewer scorecards to produce clear, evidence-backed decision support reports.',
    highlights: [
      'Per-question technical and communication scoring',
      'Human interviewer feedback forms and automated summarization',
      'Full evaluation audit trail per candidate',
    ],
    ctaLabel: 'View Interviews',
    ctaPath: '/interviews',
    secondaryLabel: 'View Analytics',
    secondaryPath: '/analytics',
  },
  shortlisting: {
    badge: 'Stage 03 · HR Decision Gate',
    title: 'Human-Controlled Shortlisting',
    description:
      'Ranks qualified applicants transparently and pauses at an HR Review Gate before scheduling interviews or authorizing candidate communications.',
    highlights: [
      'One-click shortlist approval or human override in Kanban view',
      'Email drafts require explicit HR authorization before sending',
      'Real-time funnel conversion and bottleneck analytics',
    ],
    ctaLabel: 'Open Candidate Directory',
    ctaPath: '/candidates',
    secondaryLabel: 'Login',
    secondaryPath: '/login',
  },
};

export default function LandingPage() {
  const navigate = useNavigate();
  const { isAuthenticated, isCandidate } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const [activeFeature, setActiveFeature] = useState(null);
  const ease = [0.16, 1, 0.3, 1];

  const handleProtectedNav = (path) => {
    setMenuOpen(false);
    setActiveFeature(null);
    if (!isAuthenticated && path !== '/login' && path !== '/signup') {
      navigate('/login');
      return;
    }
    navigate(path);
  };

  const CustomLogo = () => (
    <img
      src="/favicon-brand.png"
      alt="TalentNode Logo"
      style={{ width: '32px', height: '32px', objectFit: 'contain', borderRadius: '50%' }}
    />
  );

  const GridIcon = () => (
    <svg width="14" height="14" viewBox="0 0 14 14" fill="none" xmlns="http://www.w3.org/2000/svg">
      <circle cx="3.5" cy="3.5" r="2" fill="white" />
      <circle cx="10.5" cy="3.5" r="2" fill="white" />
      <circle cx="3.5" cy="10.5" r="2" fill="white" />
      <circle cx="10.5" cy="10.5" r="2" fill="white" />
    </svg>
  );

  const feature = activeFeature ? FEATURE_CARDS[activeFeature] : null;

  return (
    <div className="landing-container">
      {/* Background Video */}
      <motion.div
        className="video-wrapper"
        initial={{ opacity: 0, scale: 1.05, x: '-50%', y: '-50%' }}
        animate={{ opacity: 1, scale: 1, x: '-50%', y: '-50%' }}
        transition={{ duration: 1.8, ease }}
      >
        <video
          className="bg-video"
          src="https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/hf_20260508_215831_c6a8989c-d716-4d8d-8745-e972a2eec711.mp4"
          autoPlay
          muted
          playsInline
          loop
        />
      </motion.div>

      {/* Navbar */}
      <motion.nav
        className="landing-nav"
        initial={{ y: -16, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ duration: 0.8, ease }}
      >
        <div className="nav-left relative">
          <button
            type="button"
            className="nav-logo-group bg-transparent border-0 cursor-pointer p-0"
            onClick={() => {
              setMenuOpen(false);
              setActiveFeature(null);
              if (isAuthenticated) {
                navigate(isCandidate ? '/portal' : '/dashboard');
              }
            }}
          >
            <CustomLogo />
            <span className="brand-text">TalentNode</span>
          </button>

          <button
            type="button"
            className="menu-btn"
            onClick={() => {
              setMenuOpen((prev) => !prev);
              setActiveFeature(null);
            }}
            aria-expanded={menuOpen}
          >
            <div className="menu-btn-circle">
              {menuOpen ? <X size={12} strokeWidth={3} /> : <Plus size={12} strokeWidth={3} />}
            </div>
            Menu
          </button>

          <div className="tags-pill">
            <button
              type="button"
              onClick={() => {
                setMenuOpen(false);
                setActiveFeature('ai-interviews');
              }}
              className="bg-transparent border-0 cursor-pointer font-medium text-xs text-black hover:opacity-65 transition-opacity p-0"
            >
              AI Interviews
            </button>
            <button
              type="button"
              onClick={() => {
                setMenuOpen(false);
                setActiveFeature('smart-pipelines');
              }}
              className="bg-transparent border-0 cursor-pointer font-medium text-xs text-black hover:opacity-65 transition-opacity p-0"
            >
              Smart Pipelines
            </button>
          </div>

          {/* Interactive Menu Dropdown */}
          <AnimatePresence>
            {menuOpen && (
              <motion.div
                initial={{ opacity: 0, y: -8, scale: 0.97 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -8, scale: 0.97 }}
                transition={{ duration: 0.18 }}
                className="absolute top-12 left-0 w-72 bg-white/95 backdrop-blur-xl rounded-2xl border border-black/10 shadow-2xl p-3 z-50"
              >
                <p className="text-[10px] font-semibold uppercase tracking-wider text-black/45 px-2.5 py-1">
                  Platform Workspaces
                </p>
                <div className="flex flex-col gap-1 mt-1">
                  <button
                    type="button"
                    onClick={() => handleProtectedNav('/dashboard')}
                    className="flex items-center gap-2.5 w-full text-left px-3 py-2 rounded-xl hover:bg-black/5 text-xs font-medium text-black transition-colors border-0 bg-transparent cursor-pointer"
                  >
                    <Briefcase size={15} /> Recruiter Dashboard
                  </button>
                  <button
                    type="button"
                    onClick={() => handleProtectedNav('/pipeline')}
                    className="flex items-center gap-2.5 w-full text-left px-3 py-2 rounded-xl hover:bg-black/5 text-xs font-medium text-black transition-colors border-0 bg-transparent cursor-pointer"
                  >
                    <Workflow size={15} /> Visual Kanban Pipeline
                  </button>
                  <button
                    type="button"
                    onClick={() => handleProtectedNav('/analytics')}
                    className="flex items-center gap-2.5 w-full text-left px-3 py-2 rounded-xl hover:bg-black/5 text-xs font-medium text-black transition-colors border-0 bg-transparent cursor-pointer"
                  >
                    <BarChart3 size={15} /> Recruitment Analytics
                  </button>
                  <button
                    type="button"
                    onClick={() => handleProtectedNav('/assistant')}
                    className="flex items-center gap-2.5 w-full text-left px-3 py-2 rounded-xl hover:bg-black/5 text-xs font-medium text-black transition-colors border-0 bg-transparent cursor-pointer"
                  >
                    <Bot size={15} /> AI Recruitment Assistant
                  </button>
                  <button
                    type="button"
                    onClick={() => handleProtectedNav('/portal')}
                    className="flex items-center gap-2.5 w-full text-left px-3 py-2 rounded-xl hover:bg-black/5 text-xs font-medium text-black transition-colors border-0 bg-transparent cursor-pointer"
                  >
                    <UserCheck size={15} /> Candidate Portal
                  </button>
                </div>

                <div className="border-t border-black/10 mt-2.5 pt-2.5 flex gap-2">
                  <button
                    type="button"
                    onClick={() => navigate('/login')}
                    className="flex-1 py-2 rounded-full bg-black text-white text-xs font-medium border-0 cursor-pointer hover:opacity-85"
                  >
                    Login
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate('/signup')}
                    className="flex-1 py-2 rounded-full bg-black/5 text-black text-xs font-medium border border-black/10 cursor-pointer hover:bg-black/10"
                  >
                    Sign up
                  </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        <div className="nav-right">
          <button
            type="button"
            className="right-pill cursor-pointer border-0 hover:bg-[#e8e8ec] transition-colors"
            onClick={() => {
              setMenuOpen(false);
              setActiveFeature('talent-network');
            }}
          >
            <div className="grid-icon-circle">
              <GridIcon />
            </div>
            Talent Network
          </button>
        </div>
      </motion.nav>

      {/* Interactive Feature / Stage Modal */}
      <AnimatePresence>
        {feature && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 bg-black/35 backdrop-blur-xs flex items-center justify-center p-4"
            onClick={() => setActiveFeature(null)}
          >
            <motion.div
              initial={{ opacity: 0, y: 16, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 16, scale: 0.97 }}
              transition={{ duration: 0.2 }}
              onClick={(e) => e.stopPropagation()}
              className="w-full max-w-lg bg-white rounded-3xl border border-black/10 shadow-2xl p-7 relative text-left"
            >
              <button
                type="button"
                onClick={() => setActiveFeature(null)}
                className="absolute top-5 right-5 w-8 h-8 rounded-full bg-black/5 hover:bg-black/10 flex items-center justify-center border-0 cursor-pointer text-black"
                aria-label="Close"
              >
                <X size={15} />
              </button>

              <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider px-3 py-1 rounded-full bg-black/5 text-black/75">
                <Sparkles size={12} /> {feature.badge}
              </span>

              <h2 className="text-2xl font-semibold text-black mt-3 tracking-tight">
                {feature.title}
              </h2>
              <p className="text-sm text-black/65 mt-2 leading-relaxed">{feature.description}</p>

              <ul className="mt-4 space-y-2">
                {feature.highlights.map((item) => (
                  <li key={item} className="flex items-start gap-2 text-xs text-black/80">
                    <CheckCircle2 size={14} className="shrink-0 mt-0.5 text-emerald-600" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>

              <div className="flex flex-wrap items-center gap-3 mt-6 pt-5 border-t border-black/10">
                <button
                  type="button"
                  onClick={() => handleProtectedNav(feature.ctaPath)}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-black text-white text-xs font-medium border-0 cursor-pointer hover:opacity-85 transition-opacity"
                >
                  <span>{feature.ctaLabel}</span>
                  <ArrowRight size={13} />
                </button>
                <button
                  type="button"
                  onClick={() => handleProtectedNav(feature.secondaryPath)}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-white text-black text-xs font-medium border border-black/15 cursor-pointer hover:bg-black/5 transition-colors"
                >
                  {feature.secondaryLabel}
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Footer */}
      <motion.div
        className="landing-footer"
        initial={{ y: 20, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ duration: 1, delay: 0.5, ease }}
      >
        <div className="footer-left">
          <motion.div
            className="subtitle-line"
            initial={{ y: 16, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ duration: 0.8, delay: 0.6, ease }}
          >
            <div className="dot" />
            <span>Next-generation recruitment platform</span>
          </motion.div>

          <motion.h1
            className="heading"
            initial={{ y: 20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ duration: 0.8, delay: 0.8, ease }}
          >
            Intelligent Hiring, <br /> Zero Compromises.
          </motion.h1>

          <motion.div
            className="buttons-group"
            initial={{ y: 16, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ duration: 0.8, delay: 1.0, ease }}
          >
            <button type="button" className="btn-primary" onClick={() => navigate('/login')}>
              Login
            </button>
            <button type="button" className="btn-secondary" onClick={() => navigate('/signup')}>
              Sign up
            </button>
          </motion.div>
        </div>

        <div className="footer-right">
          <button
            type="button"
            className="tag-pill cursor-pointer hover:bg-black hover:text-white transition-colors"
            onClick={() => {
              setMenuOpen(false);
              setActiveFeature('screening');
            }}
          >
            Screening
          </button>
          <button
            type="button"
            className="tag-pill cursor-pointer hover:bg-black hover:text-white transition-colors"
            onClick={() => {
              setMenuOpen(false);
              setActiveFeature('evaluation');
            }}
          >
            Evaluation
          </button>
          <button
            type="button"
            className="tag-pill cursor-pointer hover:bg-black hover:text-white transition-colors"
            onClick={() => {
              setMenuOpen(false);
              setActiveFeature('shortlisting');
            }}
          >
            Shortlisting
          </button>
        </div>
      </motion.div>
    </div>
  );
}
