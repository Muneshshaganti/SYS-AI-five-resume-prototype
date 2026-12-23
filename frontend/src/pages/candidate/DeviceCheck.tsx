
import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';

const TOKEN_KEY = 'sysai_assessment_token';

// Keep the stream available when navigating from DeviceCheck to Exam.
export let assessmentWebcamStream: MediaStream | null = null;

export default function DeviceCheck() {
  const navigate = useNavigate();
  const videoRef = useRef<HTMLVideoElement | null>(null);

  const [loading, setLoading] = useState(true);
  const [webcamEnabled, setWebcamEnabled] = useState(false);
  const [cameraReady, setCameraReady] = useState(false);
  const [cameraError, setCameraError] = useState('');
  const [generalError, setGeneralError] = useState('');

  // Check consent and request webcam access.
  useEffect(() => {
    let active = true;

    const initializeCamera = async () => {
      const token = sessionStorage.getItem(TOKEN_KEY) || '';

      if (!token) {
        setGeneralError(
          'Invitation token is missing. Please reopen your invitation link.'
        );
        setLoading(false);
        return;
      }

      try {
        const response = await api.get(
          '/candidate-assessments/invitation',
          {
            headers: {
              'X-Assessment-Token': token,
            },
          }
        );

        const consentGiven = Boolean(response.data?.webcam_enabled);

        if (!active) return;

        setWebcamEnabled(consentGiven);

        if (!consentGiven) {
          setLoading(false);
          return;
        }

        if (!navigator.mediaDevices?.getUserMedia) {
          setCameraError(
            'Camera access is unavailable. Please use HTTPS or localhost with a supported browser.'
          );
          setLoading(false);
          return;
        }

        const stream = await navigator.mediaDevices.getUserMedia({
          video: true,
          audio: false,
        });

        if (!active) {
          stream.getTracks().forEach(track => track.stop());
          return;
        }

        assessmentWebcamStream = stream;

        // The video element is rendered after cameraReady becomes true.
        setCameraReady(true);
        setLoading(false);

      } catch (error: any) {
        if (!active) return;

        if (error?.response) {
          setGeneralError(
            error.response.data?.detail ||
            'Unable to verify your webcam consent.'
          );
        } else {
          setCameraError(
            'Camera permission was denied or the camera is unavailable. You can continue without webcam preview.'
          );
        }

        setLoading(false);
      }
    };

    void initializeCamera();

    return () => {
      active = false;
    };
  }, []);

  // Attach the stream after the video element has rendered.
  useEffect(() => {
    if (
      !cameraReady ||
      !videoRef.current ||
      !assessmentWebcamStream
    ) {
      return;
    }

    const video = videoRef.current;
    video.srcObject = assessmentWebcamStream;

    void video.play().catch(() => {
      setCameraError('Unable to display the webcam preview.');
      setCameraReady(false);
    });

  }, [cameraReady]);

  const openAssessment = () => {
    navigate('/candidate-view/exam');
  };

  return (
    <div className="cand-shell">
      <div className="cand-card" style={{ maxWidth: '640px' }}>

        <h2
          style={{
            fontSize: '21px',
            textAlign: 'center',
            marginBottom: '12px',
          }}
        >
          Before you begin
        </h2>

        <p className="text-sm text-slate mb-16">
          Please keep a stable internet connection. Your answers are
          saved to the server as you work. The server enforces the
          assessment expiry time.
        </p>

        {loading && (
          <div className="alert alert-amber mb-16" role="status">
            Checking webcam consent and preparing your device...
          </div>
        )}

        {generalError && (
          <div className="alert alert-amber mb-16" role="alert">
            {generalError}
          </div>
        )}

        {!loading && !generalError && (
          <section className="card card-pad mb-16">
            <b>Webcam check</b>

            {!webcamEnabled && (
              <p className="text-sm text-slate mt-8">
                You did not enable optional webcam access.
                You can continue with the assessment without webcam preview.
              </p>
            )}

            {webcamEnabled && (
              <>
                <p className="text-sm text-slate mt-8 mb-12">
                  Webcam consent was recorded. Your camera preview is
                  shown below. Video is not recorded or uploaded.
                </p>

                {cameraReady ? (
                  <video
                    ref={videoRef}
                    autoPlay
                    muted
                    playsInline
                    style={{
                      width: '100%',
                      maxHeight: '320px',
                      objectFit: 'cover',
                      borderRadius: '10px',
                      background: '#111',
                    }}
                  />
                ) : (
                  <div className="alert alert-amber" role="status">
                    {cameraError || 'Camera preview is not available.'}
                  </div>
                )}
              </>
            )}
          </section>
        )}

        <button
          className="btn btn-primary w-full"
          style={{ justifyContent: 'center' }}
          disabled={loading || Boolean(generalError)}
          onClick={openAssessment}
        >
          Open assessment
        </button>

      </div>
    </div>
  );
}
