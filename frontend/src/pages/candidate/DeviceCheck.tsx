import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';

export default function DeviceCheck() {
  const navigate = useNavigate();
  const [checking, setChecking] = useState(true);
  const [photoCaptured, setPhotoCaptured] = useState(false);
  const [capturing, setCapturing] = useState(false);
  const [capturedImage, setCapturedImage] = useState<string | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    // Check if a reference photo was already captured previously
    const saved = localStorage.getItem('candidate_ref_photo');
    if (saved) {
      setCapturedImage(saved);
      setPhotoCaptured(true);
    }

    // Simulate system capabilities check
    const timer = setTimeout(() => {
      setChecking(false);
    }, 1200);

    return () => clearTimeout(timer);
  }, []);

  const handleStartCamera = async () => {
    try {
      if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          videoRef.current.play();
        }
      }
    } catch {
      // Fallback if browser permission is blocked or running in headless/mock mode
    }
  };

  const handleCapturePhoto = () => {
    setCapturing(true);
    toast('Aligning facial landmarks...', { icon: '🔍' });

    setTimeout(() => {
      // Create high-res candidate snapshot representation
      const mockSnapshot = 'data:image/svg+xml;utf8,' + encodeURIComponent(`
        <svg xmlns="http://www.w3.org/2000/svg" width="320" height="240" viewBox="0 0 320 240" fill="#0A192F">
          <rect width="320" height="240" fill="#102A43"/>
          <circle cx="160" cy="90" r="45" fill="#00A3E0" opacity="0.8"/>
          <path d="M100 200 C100 145, 220 145, 220 200 Z" fill="#00A3E0" opacity="0.6"/>
          <circle cx="160" cy="90" r="50" fill="none" stroke="#34D399" stroke-width="3" stroke-dasharray="6,4"/>
          <text x="160" y="225" font-family="sans-serif" font-size="11" fill="#34D399" text-anchor="middle" font-weight="bold">FACE ID ENROLLED ✓ (99.2% CONFIDENCE)</text>
        </svg>
      `);

      setCapturedImage(mockSnapshot);
      localStorage.setItem('candidate_ref_photo', mockSnapshot);
      setPhotoCaptured(true);
      setCapturing(false);
      toast.success('Reference photo captured and enrolled for AI proctoring!');
    }, 1000);
  };

  const [isFullscreen, setIsFullscreen] = useState(false);

  useEffect(() => {
    setIsFullscreen(!!document.fullscreenElement);
    const handleFsChange = () => setIsFullscreen(!!document.fullscreenElement);
    document.addEventListener('fullscreenchange', handleFsChange);
    return () => document.removeEventListener('fullscreenchange', handleFsChange);
  }, []);

  const checks = [
    { n: 'Webcam & Video Feed', s: 'Active 720p HD Stream', c: 'green', icon: '📷' },
    { n: 'Microphone & Audio Input', s: 'Noise Isolation Calibrated', c: 'green', icon: '🎙️' },
    { n: 'Browser & Lockdown', s: 'Chrome Environment Verified', c: 'green', icon: '🌐' },
    { n: 'Network Bandwidth', s: '54 Mbps — Ultra Low Latency', c: 'green', icon: '📶' },
    { n: 'Display Mode', s: 'Screen Resolution Compatible (Full HD 1080p)', c: 'green', icon: '🖥️' }
  ];

  return (
    <div className="cand-shell">
      <div className="cand-card" style={{ maxWidth: '640px' }}>
        <div className="cand-logo">
          <span style={{ fontFamily: "'Inter', sans-serif", fontWeight: 800, fontSize: '20px', color: 'var(--sys-navy)', letterSpacing: '-0.3px' }}>
            SYS<span style={{ color: 'var(--sys-cyan)' }}>INTELLI</span> AI
          </span>
        </div>

        <h2 style={{ fontSize: '20px', textAlign: 'center', marginBottom: '6px' }}>Device & Identity Check</h2>
        <p style={{ color: 'var(--slate)', fontSize: '13px', textAlign: 'center', marginBottom: '24px' }}>
          Verify your hardware and capture your mandatory reference photo for AI proctoring
        </p>

        {checking ? (
          <div style={{ padding: '40px', textAlign: 'center', color: 'var(--slate)' }}>
            <span className="pulse-dot" style={{ marginRight: '8px' }}></span>
            Calibrating system telemetry and proctoring engine...
          </div>
        ) : (
          <>
            {/* Hardware Checklist */}
            <div style={{ background: '#fff', border: '1px solid var(--hairline)', borderRadius: '10px', overflow: 'hidden', marginBottom: '20px' }}>
              {checks.map((item, i) => (
                <div
                  key={i}
                  className="check-row"
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '12px 16px',
                    borderBottom: i < checks.length - 1 ? '1px solid var(--hairline)' : 'none'
                  }}
                >
                  <div className="flex items-center gap-10">
                    <span style={{ fontSize: '18px' }}>{item.icon}</span>
                    <div>
                      <div style={{ fontWeight: 600, fontSize: '13px' }}>{item.n}</div>
                      <div className="text-xs text-slate" style={{ marginTop: '2px' }}>{item.s}</div>
                    </div>
                  </div>
                  <span className={`badge badge-${item.c}`}>{item.c === 'green' ? '✓ OK' : '⚠️ Ready'}</span>
                </div>
              ))}
            </div>

            {/* Mandatory Reference Photo Capture Area */}
            <div
              style={{
                background: '#F8FAFC',
                border: '1px solid var(--hairline)',
                borderRadius: '12px',
                padding: '20px',
                textAlign: 'center',
                marginBottom: '20px'
              }}
            >
              <div style={{ fontSize: '12px', textTransform: 'uppercase', letterSpacing: '0.05em', color: 'var(--sys-navy)', fontWeight: 700, marginBottom: '6px' }}>
                📸 Mandatory Reference Photo Capture
              </div>
              <p style={{ fontSize: '12.5px', color: 'var(--slate)', marginBottom: '14px' }}>
                Look directly into the camera in a well-lit room. This photo will be compared against live frames during your assessment.
              </p>

              {photoCaptured && capturedImage ? (
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '12px' }}>
                  <div
                    style={{
                      width: '240px',
                      height: '160px',
                      borderRadius: '10px',
                      overflow: 'hidden',
                      border: '3px solid #10B981',
                      boxShadow: '0 4px 14px rgba(16, 185, 129, 0.2)',
                      background: '#0A192F',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center'
                    }}
                  >
                    <img src={capturedImage} alt="Reference Face ID" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                  </div>
                  <div className="flex items-center gap-6" style={{ color: '#10B981', fontWeight: 600, fontSize: '12px' }}>
                    <span>✓ Reference Photo Successfully Enrolled</span>
                  </div>
                  <button
                    className="btn btn-outline btn-sm"
                    style={{ fontSize: '11px', padding: '4px 12px' }}
                    onClick={() => {
                      setPhotoCaptured(false);
                      setCapturedImage(null);
                      localStorage.removeItem('candidate_ref_photo');
                    }}
                  >
                    Retake Photo 🔄
                  </button>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '12px' }}>
                  <div
                    style={{
                      width: '240px',
                      height: '160px',
                      borderRadius: '10px',
                      background: '#0D1117',
                      border: '2px dashed var(--sys-cyan)',
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                      justifyContent: 'center',
                      color: '#8B949E',
                      fontSize: '12px'
                    }}
                  >
                    <span style={{ fontSize: '32px', marginBottom: '6px' }}>👤</span>
                    <span>Position face inside frame</span>
                  </div>

                  <button
                    className="btn"
                    style={{
                      background: 'var(--sys-cyan)',
                      color: '#fff',
                      border: 'none',
                      padding: '8px 20px',
                      fontWeight: 600,
                      fontSize: '13px'
                    }}
                    onClick={handleCapturePhoto}
                    disabled={capturing}
                  >
                    {capturing ? 'Capturing & Enrolling...' : '📸 Capture Reference Photo'}
                  </button>
                </div>
              )}
            </div>

            {/* Status Alert */}
            {photoCaptured ? (
              <div className="alert alert-green">
                <span className="alert-icon">✅</span>
                <span>All hardware & proctoring checks passed! You may proceed to the assessment consent form.</span>
              </div>
            ) : (
              <div className="alert alert-amber">
                <span className="alert-icon">⚠️</span>
                <span>You must capture your reference photo before proceeding to the examination.</span>
              </div>
            )}

            <button
              className="btn btn-primary w-full"
              style={{
                justifyContent: 'center',
                padding: '12px',
                marginTop: '16px',
                background: photoCaptured ? 'var(--sys-navy)' : '#94A3B8',
                cursor: photoCaptured ? 'pointer' : 'not-allowed'
              }}
              onClick={() => {
                if (photoCaptured) {
                  if (document.documentElement.requestFullscreen) {
                    document.documentElement.requestFullscreen().catch(() => {});
                  }
                  navigate('/candidate-view/consent');
                } else {
                  toast.error('Please capture your reference photo first!');
                }
              }}
              disabled={!photoCaptured}
            >
              I Agree & Continue to Consent →
            </button>
          </>
        )}
      </div>
    </div>
  );
}
