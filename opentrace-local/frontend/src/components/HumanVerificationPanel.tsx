import React, { useState, useEffect, useRef } from 'react';
import { ShieldAlert, RefreshCw, CheckCircle2, ExternalLink, Clock, Play } from 'lucide-react';
import { Challenge } from '../types';
import { apiClient } from '../api/client';

interface HumanVerificationPanelProps {
  investigationId: string;
  challenges: Challenge[];
  onChallengeUpdated: () => void;
}

export const HumanVerificationPanel: React.FC<HumanVerificationPanelProps> = ({
  investigationId,
  challenges,
  onChallengeUpdated,
}) => {
  const pendingChallenges = challenges.filter(
    (c) => c.status === 'awaiting_human_verification'
  );

  const [activeChallengeId, setActiveChallengeId] = useState<string | null>(
    pendingChallenges.length > 0 ? pendingChallenges[0].id : null
  );

  useEffect(() => {
    if (pendingChallenges.length > 0 && !activeChallengeId) {
      setActiveChallengeId(pendingChallenges[0].id);
    }
  }, [pendingChallenges, activeChallengeId]);

  const activeChallenge = challenges.find((c) => c.id === activeChallengeId);

  const [timeLeft, setTimeLeft] = useState<number>(120);
  const [sessionStarted, setSessionStarted] = useState<boolean>(false);
  const [manualAnswer, setManualAnswer] = useState<string>('');
  const [frameData, setFrameData] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);

  const wsRef = useRef<WebSocket | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  // Timer countdown
  useEffect(() => {
    if (!activeChallenge || activeChallenge.status !== 'awaiting_human_verification') {
      return;
    }

    const timer = setInterval(() => {
      setTimeLeft((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          handleTimeout();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(timer);
  }, [activeChallenge]);

  const handleTimeout = async () => {
    if (!activeChallenge) return;
    try {
      await apiClient.cancelChallenge(investigationId, activeChallenge.id);
      setStatusMessage('Verification session timed out. Source marked as skipped.');
      onChallengeUpdated();
    } catch (err) {
      console.error('Error handling timeout:', err);
    }
  };

  const startSession = async () => {
    if (!activeChallenge) return;
    setIsSubmitting(true);
    try {
      await apiClient.openChallengeSession(investigationId, activeChallenge.id);
      setSessionStarted(true);
      connectWebSocket(activeChallenge.id);
    } catch (err) {
      console.error('Failed to open browser session:', err);
      setStatusMessage('Failed to start browser session. You can retry or skip.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const connectWebSocket = (challengeId: string) => {
    if (wsRef.current) {
      wsRef.current.close();
    }

    const streamUrl = apiClient.getChallengeStreamUrl(investigationId, challengeId);
    const ws = new WebSocket(streamUrl);
    wsRef.current = ws;

    ws.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        if (payload.type === 'frame' && payload.data) {
          setFrameData(payload.data);
        }
        if (payload.status === 'resolved') {
          setStatusMessage('Verified — resuming scan for this source.');
          onChallengeUpdated();
          ws.close();
        } else if (payload.status === 'timeout') {
          setStatusMessage('Challenge verification timed out.');
          onChallengeUpdated();
          ws.close();
        }
      } catch (err) {
        console.error('WebSocket parse error:', err);
      }
    };
  };

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!canvasRef.current || !wsRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * 1280;
    const y = ((e.clientY - rect.top) / rect.height) * 800;

    wsRef.current.send(
      JSON.stringify({
        type: 'click',
        x,
        y,
        button: e.button === 2 ? 'right' : 'left',
      })
    );
  };

  const handleResolveStatic = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeChallenge || !manualAnswer.trim()) return;

    setIsSubmitting(true);
    try {
      await apiClient.resolveChallenge(investigationId, activeChallenge.id, manualAnswer.trim());
      setStatusMessage('Verified — resuming scan for this source.');
      onChallengeUpdated();
    } catch (err) {
      console.error('Failed to resolve static image challenge:', err);
      setStatusMessage('Resolution failed. Please try again.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSkip = async () => {
    if (!activeChallenge) return;
    setIsSubmitting(true);
    try {
      await apiClient.cancelChallenge(investigationId, activeChallenge.id);
      setStatusMessage('Skipped source challenge.');
      onChallengeUpdated();
    } catch (err) {
      console.error('Failed to skip challenge:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  if (pendingChallenges.length === 0) {
    return null;
  }

  return (
    <div className="bg-slate-900 border border-amber-500/40 rounded-xl p-5 shadow-2xl mb-6 text-slate-100">
      {/* Banner Header */}
      <div className="flex items-start justify-between border-b border-slate-800 pb-4 mb-4">
        <div className="flex items-center space-x-3">
          <div className="p-2.5 bg-amber-500/10 text-amber-400 rounded-lg border border-amber-500/30">
            <ShieldAlert className="w-6 h-6 animate-pulse" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-amber-400 flex items-center gap-2">
              Human Verification Checkpoint Needed
              <span className="text-xs bg-amber-500/20 text-amber-300 px-2 py-0.5 rounded-full border border-amber-500/30 font-medium">
                {pendingChallenges.length} pending
              </span>
            </h3>
            <p className="text-xs text-slate-400 mt-1">
              This source requires human verification to continue. Solve it below — the app will not attempt this automatically.
            </p>
          </div>
        </div>

        {/* Timer */}
        <div className="flex items-center space-x-2 bg-slate-800/80 px-3 py-1.5 rounded-lg border border-slate-700">
          <Clock className="w-4 h-4 text-amber-400" />
          <span className="text-sm font-mono font-bold text-amber-300">
            {Math.floor(timeLeft / 60)}:{(timeLeft % 60).toString().padStart(2, '0')}
          </span>
        </div>
      </div>

      {/* Challenge Selection Tabs */}
      {pendingChallenges.length > 1 && (
        <div className="flex space-x-2 mb-4 overflow-x-auto pb-1">
          {pendingChallenges.map((c) => (
            <button
              key={c.id}
              onClick={() => setActiveChallengeId(c.id)}
              className={`px-3 py-1.5 text-xs font-semibold rounded-md transition-all ${
                activeChallengeId === c.id
                  ? 'bg-amber-500 text-slate-950 shadow-md'
                  : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              {c.provider} ({c.challenge_type})
            </button>
          ))}
        </div>
      )}

      {activeChallenge && (
        <div className="space-y-4">
          <div className="flex items-center justify-between text-xs text-slate-400 bg-slate-950/60 p-2.5 rounded-lg border border-slate-800">
            <div>
              <span className="text-slate-500">Provider:</span>{' '}
              <strong className="text-slate-200">{activeChallenge.provider}</strong>
            </div>
            {activeChallenge.target_url && (
              <div className="flex items-center space-x-1 truncate max-w-md">
                <span className="text-slate-500">Target:</span>
                <span className="text-slate-300 truncate font-mono">{activeChallenge.target_url}</span>
              </div>
            )}
          </div>

          {/* Browser Relay Mode */}
          {activeChallenge.challenge_type === 'browser_relay' && (
            <div className="space-y-3">
              {!sessionStarted ? (
                <div className="bg-slate-950 p-6 rounded-lg border border-slate-800 text-center space-y-3">
                  <p className="text-sm text-slate-300">
                    A visible browser session will open locally (or stream here) so you can solve the CAPTCHA widget directly.
                  </p>
                  <button
                    onClick={startSession}
                    disabled={isSubmitting}
                    className="inline-flex items-center space-x-2 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold px-5 py-2.5 rounded-lg text-sm transition-all shadow-lg shadow-amber-500/10 disabled:opacity-50"
                  >
                    <Play className="w-4 h-4 fill-slate-950" />
                    <span>Launch Live Browser Session</span>
                  </button>
                </div>
              ) : (
                <div className="bg-slate-950 rounded-lg p-3 border border-slate-800 space-y-2">
                  <div className="flex items-center justify-between text-xs text-slate-400">
                    <span className="flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
                      Live Stream Active — Click inside canvas or interact in opened browser window
                    </span>
                    {activeChallenge.target_url && (
                      <a
                        href={activeChallenge.target_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-amber-400 hover:underline flex items-center gap-1"
                      >
                        Open Target <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>

                  {frameData ? (
                    <div ref={canvasRef as any} className="relative border border-slate-700 rounded overflow-hidden">
                      <img
                        src={frameData}
                        alt="Browser Live Frame"
                        className="w-full h-auto cursor-crosshair"
                        onClick={(e) => {
                          if (!canvasRef.current) return;
                          handleCanvasClick(e as unknown as React.MouseEvent<HTMLCanvasElement>);
                        }}
                      />
                    </div>
                  ) : (
                    <div className="h-64 flex items-center justify-center bg-slate-900 rounded text-slate-500 text-sm">
                      <RefreshCw className="w-5 h-5 animate-spin mr-2" /> Loading browser viewport stream...
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Static Image CAPTCHA Fallback Mode */}
          {activeChallenge.challenge_type === 'static_image' && (
            <form onSubmit={handleResolveStatic} className="bg-slate-950 p-4 rounded-lg border border-slate-800 space-y-3">
              <div className="text-xs text-slate-300 font-semibold">
                Static Image CAPTCHA — Enter the text displayed in the image below:
              </div>
              {activeChallenge.challenge_image_base64 && (
                <div className="p-3 bg-white/5 rounded border border-slate-800 inline-block">
                  <img
                    src={`data:image/png;base64,${activeChallenge.challenge_image_base64}`}
                    alt="CAPTCHA Challenge"
                    className="max-h-24 rounded border border-slate-700"
                  />
                </div>
              )}
              <div className="flex items-center space-x-2">
                <input
                  type="text"
                  value={manualAnswer}
                  onChange={(e) => setManualAnswer(e.target.value)}
                  placeholder="Enter manual CAPTCHA text..."
                  className="flex-1 bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-amber-500"
                  required
                />
                <button
                  type="submit"
                  disabled={isSubmitting || !manualAnswer.trim()}
                  className="bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold px-4 py-2 rounded-lg transition-all disabled:opacity-50"
                >
                  Submit Code
                </button>
              </div>
            </form>
          )}

          {/* Status Message */}
          {statusMessage && (
            <div className="p-3 rounded-lg bg-slate-800 text-xs text-amber-300 flex items-center gap-2 border border-slate-700">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              <span>{statusMessage}</span>
            </div>
          )}

          {/* Action Buttons */}
          <div className="flex justify-end space-x-3 pt-2">
            <button
              type="button"
              onClick={handleSkip}
              disabled={isSubmitting}
              className="text-xs text-slate-400 hover:text-slate-200 px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 transition-all border border-slate-700"
            >
              Skip this source
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
