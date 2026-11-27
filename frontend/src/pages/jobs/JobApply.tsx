import React, { useState, useRef, useCallback, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Webcam from 'react-webcam';
import { Camera, UploadCloud, CheckCircle2, ChevronRight, FileText } from 'lucide-react';
import { api } from '../../lib/api';
import toast from 'react-hot-toast';

export default function JobApply() {
  const { jobId } = useParams();
  const navigate = useNavigate();
  const [step, setStep] = useState(1);
  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const [photoSrc, setPhotoSrc] = useState<string | null>(null);
  const [examToken, setExamToken] = useState<string>("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");

  useEffect(() => {
    // Pre-fill from auth if available
    setFullName(localStorage.getItem('user_name') || '');
    setEmail(localStorage.getItem('user_email') || '');
  }, []);

  const webcamRef = useRef<Webcam>(null);

  const capturePhoto = useCallback(() => {
    if (webcamRef.current) {
      const imageSrc = webcamRef.current.getScreenshot();
      setPhotoSrc(imageSrc);
    }
  }, [webcamRef]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (step < 3) {
      setStep(step + 1);
      return;
    }

    // Final step - submit to backend
    if (!resumeFile || !photoSrc) {
      toast.error("Please provide both resume and photo verification.");
      return;
    }

    setIsSubmitting(true);
    const toastId = toast.loading("Submitting application...");

    try {
      // 1. Create Candidate Profile
      const candidateRes = await api.post('/candidates/', {
        full_name: fullName,
        email: email
      });
      const candidateId = candidateRes.data.id;

      // 2. Upload Photo
      const blob = await fetch(photoSrc).then((r) => r.blob());
      const photoFormData = new FormData();
      photoFormData.append('file', blob, 'photo.jpg');
      await api.post(`/candidates/${candidateId}/photo`, photoFormData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      // 3. Upload Resume
      const resumeFormData = new FormData();
      resumeFormData.append('file', resumeFile);
      await api.post(`/resumes/upload?candidate_id=${candidateId}`, resumeFormData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      // 4. Create Application
      const appRes = await api.post('/candidates/applications', {
        candidate_id: candidateId,
        job_id: jobId || '00000000-0000-0000-0000-000000000000'
      });

      const token = appRes.data.exam_token || `test-session-${jobId}`;
      setExamToken(token);

      toast.success("Application submitted successfully!", { id: toastId });
      setStep(4);
    } catch (err: any) {
      const msg = err?.response?.data?.detail || "Failed to submit application. Please try again.";
      toast.error(msg, { id: toastId });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#07070e] text-white flex items-center justify-center p-4">
      <div className="max-w-2xl w-full bg-white/5 border border-white/10 rounded-2xl p-8 backdrop-blur-md">

        {/* Progress bar */}
        <div className="mb-8">
          <div className="flex justify-between mb-2">
            <span className={`text-sm font-medium ${step >= 1 ? 'text-indigo-400' : 'text-slate-500'}`}>Details</span>
            <span className={`text-sm font-medium ${step >= 2 ? 'text-indigo-400' : 'text-slate-500'}`}>Resume</span>
            <span className={`text-sm font-medium ${step >= 3 ? 'text-indigo-400' : 'text-slate-500'}`}>Identity</span>
          </div>
          <div className="h-2 bg-white/10 rounded-full overflow-hidden">
            <div
              className="h-full bg-indigo-500 transition-all duration-500"
              style={{ width: `${(step / 3) * 100}%` }}
            ></div>
          </div>
        </div>

        {step === 4 ? (
          <div className="text-center py-10">
            <div className="w-16 h-16 bg-green-500/20 text-green-400 rounded-full flex items-center justify-center mx-auto mb-6">
              <CheckCircle2 className="w-8 h-8" />
            </div>
            <h2 className="text-3xl font-bold mb-4">Application Submitted!</h2>
            <p className="text-slate-400 mb-8 max-w-md mx-auto">
              Your profile and identity have been verified. You can now proceed to the secure AI-proctored assessment.
            </p>
            <button
              onClick={() => navigate(`/exam/${examToken}`)}
              className="px-6 py-3 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg font-medium transition-colors inline-flex items-center gap-2"
            >
              Start Assessment <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit}>
            {step === 1 && (
              <div className="space-y-4 animate-in fade-in">
                <h2 className="text-2xl font-bold mb-6">Basic Information</h2>
                <div>
                  <label className="block text-sm font-medium text-slate-400 mb-1">Full Name</label>
                  <input required type="text" value={fullName} onChange={e => setFullName(e.target.value)} className="w-full bg-white/5 border border-white/10 rounded-lg p-3 text-white focus:outline-none focus:border-indigo-500" placeholder="John Doe" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-400 mb-1">Email Address</label>
                  <input required type="email" value={email} onChange={e => setEmail(e.target.value)} className="w-full bg-white/5 border border-white/10 rounded-lg p-3 text-white focus:outline-none focus:border-indigo-500" placeholder="john@example.com" />
                </div>
              </div>
            )}

            {step === 2 && (
              <div className="space-y-6 animate-in fade-in">
                <h2 className="text-2xl font-bold">Upload Resume</h2>
                <div className="border-2 border-dashed border-white/20 rounded-xl p-10 text-center hover:border-indigo-500/50 transition-colors cursor-pointer relative">
                  <input
                    type="file"
                    accept=".pdf,.doc,.docx"
                    className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                    onChange={(e) => setResumeFile(e.target.files?.[0] || null)}
                  />
                  {resumeFile ? (
                    <div className="flex flex-col items-center">
                      <FileText className="w-12 h-12 text-indigo-400 mb-4" />
                      <p className="text-white font-medium">{resumeFile.name}</p>
                      <p className="text-sm text-slate-400 mt-2">Click to replace</p>
                    </div>
                  ) : (
                    <div className="flex flex-col items-center">
                      <UploadCloud className="w-12 h-12 text-slate-400 mb-4" />
                      <p className="text-lg text-white font-medium mb-2">Drag & drop your resume</p>
                      <p className="text-sm text-slate-400">PDF, DOC, DOCX up to 5MB</p>
                    </div>
                  )}
                </div>
              </div>
            )}

            {step === 3 && (
              <div className="space-y-6 animate-in fade-in">
                <h2 className="text-2xl font-bold mb-2">Identity Verification</h2>
                <p className="text-slate-400 text-sm mb-6">
                  Please take a clear photo of your face. This will be used by our AI to verify your identity during the proctored exam.
                </p>

                <div className="relative bg-black rounded-xl overflow-hidden aspect-video flex items-center justify-center border border-white/10">
                  {photoSrc ? (
                    <img src={photoSrc} alt="Captured" className="w-full h-full object-cover" />
                  ) : (
                    <Webcam
                      audio={false}
                      ref={webcamRef}
                      screenshotFormat="image/jpeg"
                      className="w-full h-full object-cover"
                    />
                  )}
                </div>

                <div className="flex justify-center">
                  {!photoSrc ? (
                    <button
                      type="button"
                      onClick={capturePhoto}
                      className="flex items-center gap-2 bg-indigo-600 hover:bg-indigo-700 px-6 py-3 rounded-full font-medium transition-colors"
                    >
                      <Camera className="w-5 h-5" />
                      Capture Photo
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setPhotoSrc(null)}
                      className="flex items-center gap-2 bg-slate-700 hover:bg-slate-600 px-6 py-3 rounded-full font-medium transition-colors"
                    >
                      Retake Photo
                    </button>
                  )}
                </div>
              </div>
            )}

            <div className="mt-8 flex justify-end gap-3 pt-6 border-t border-white/10">
              {step > 1 && (
                <button
                  type="button"
                  onClick={() => setStep(step - 1)}
                  className="px-6 py-2 rounded-lg bg-white/5 hover:bg-white/10 text-white font-medium transition-colors"
                >
                  Back
                </button>
              )}
              <button
                type="submit"
                disabled={(step === 3 && !photoSrc) || isSubmitting}
                className="px-6 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white font-medium transition-colors"
              >
                {step === 3 ? (isSubmitting ? 'Submitting...' : 'Complete Application') : 'Continue'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
