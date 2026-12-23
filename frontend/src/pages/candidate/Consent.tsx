
import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../lib/api';

const TOKEN_KEY = 'sysai_assessment_token';

export default function Consent() {
  const navigate = useNavigate();

  const [consent, setConsent] = useState(false);
  const [proctoringConsent, setProctoringConsent] = useState(false);
  const [webcamConsent, setWebcamConsent] = useState(false);

  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const continueToAssessment = async () => {
    const token = sessionStorage.getItem(TOKEN_KEY) || '';

    if (!token) {
      setError('Invitation token is missing. Reopen the original invitation link.');
      return;
    }

    setSaving(true);
    setError('');

    try {
      await api.post(
        '/candidate-assessments/invitation/consent',
        {
          consent,
          proctoring_consent: proctoringConsent,
          webcam_consent: webcamConsent,
        },
        {
          headers: {
            'X-Assessment-Token': token,
          },
        }
      );

      navigate('/candidate-view/device-check');

    } catch (requestError: any) {
      setError(
        requestError?.response?.data?.detail ||
        'Consent could not be saved.'
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="cand-shell">
      <div className="cand-card">

        <h2 style={{
          fontSize: '21px',
          textAlign: 'center',
          marginBottom: '12px'
        }}>
          Assessment Consent
        </h2>

        <p className="text-sm text-slate mb-16">
          Your answers and submission time will be stored for recruitment
          review. Objective questions may be automatically graded.
          Written, scenario, debugging and coding answers require human review.
        </p>

        {/* Assessment Consent */}
        <label style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: '10px',
          fontWeight: 500,
          marginBottom: '16px'
        }}>
          <input
            type="checkbox"
            checked={consent}
            onChange={(event) => setConsent(event.target.checked)}
            style={{ marginTop: '3px' }}
          />

          <span>
            I agree to take this assessment and understand that my answers
            and assessment activity will be saved for review.
          </span>
        </label>

        {/* Browser Telemetry Consent */}
        <section className="card card-pad mb-16">
          <b>Optional browser activity telemetry</b>

          <p className="text-sm text-slate mt-8 mb-12">
            When enabled, the platform records browser-reported tab visibility,
            window focus, fullscreen exit, copy/paste occurrence and
            online/offline changes during the attempt.

            It does not capture webcam or microphone media, screen content,
            clipboard contents, keystrokes or passwords.

            These client-reported events can be inaccurate and are not proof
            of misconduct. Declining this optional setting does not prevent
            you from taking the assessment.
          </p>

          <label style={{
            display: 'flex',
            alignItems: 'flex-start',
            gap: '10px',
            fontWeight: 500
          }}>
            <input
              type="checkbox"
              checked={proctoringConsent}
              onChange={(event) =>
                setProctoringConsent(event.target.checked)
              }
              style={{ marginTop: '3px' }}
            />

            <span>
              I separately consent to this limited browser activity telemetry
              for this assessment.
            </span>
          </label>
        </section>

        {/* Webcam Consent */}
        <section className="card card-pad mb-16">
          <b>Optional webcam monitoring</b>

          <p className="text-sm text-slate mt-8 mb-12">
            If enabled, your browser will request camera permission before
            the assessment starts. A live webcam preview will be displayed
            during the assessment.

            Webcam access is separate from browser activity telemetry.
            This feature does not imply that video is recorded or uploaded.
          </p>

          <label style={{
            display: 'flex',
            alignItems: 'flex-start',
            gap: '10px',
            fontWeight: 500
          }}>
            <input
              type="checkbox"
              checked={webcamConsent}
              onChange={(event) =>
                setWebcamConsent(event.target.checked)
              }
              style={{ marginTop: '3px' }}
            />

            <span>
              I separately consent to webcam access during this assessment.
            </span>
          </label>
        </section>

        {error && (
          <div className="alert alert-amber mb-16" role="alert">
            {error}
          </div>
        )}

        <button
          className="btn btn-primary w-full"
          disabled={!consent || saving}
          onClick={() => void continueToAssessment()}
          style={{ justifyContent: 'center' }}
        >
          {saving ? 'Saving consent…' : 'Agree and continue'}
        </button>

      </div>
    </div>
  );
}
