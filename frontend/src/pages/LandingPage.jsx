import React from 'react';
import { motion } from 'motion/react';
import { Plus } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import './LandingPage.css';

export default function LandingPage() {
  const navigate = useNavigate();
  const ease = [0.16, 1, 0.3, 1];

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

  return (
    <div className="landing-container">
      {/* Background Video */}
      <motion.div 
        className="video-wrapper"
        initial={{ opacity: 0, scale: 1.05, x: "-50%", y: "-50%" }}
        animate={{ opacity: 1, scale: 1, x: "-50%", y: "-50%" }}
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
        <div className="nav-left">
          <div className="nav-logo-group">
            <CustomLogo />
            <span className="brand-text">TalentNode</span>
          </div>
          
          <button className="menu-btn">
            <div className="menu-btn-circle">
              <Plus size={12} strokeWidth={3} />
            </div>
            Menu
          </button>

          <div className="tags-pill">
            <span>AI Interviews</span>
            <span>Smart Pipelines</span>
          </div>
        </div>

        <div className="nav-right">
          <div className="right-pill">
            <div className="grid-icon-circle">
              <GridIcon />
            </div>
            Talent Network
          </div>
        </div>
      </motion.nav>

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
            <button className="btn-primary" onClick={() => navigate('/login')}>Login</button>
            <button className="btn-secondary" onClick={() => navigate('/signup')}>Sign up</button>
          </motion.div>
        </div>

        <div className="footer-right">
          <span className="tag-pill">Screening</span>
          <span className="tag-pill">Evaluation</span>
          <span className="tag-pill">Shortlisting</span>
        </div>
      </motion.div>
    </div>
  );
}
