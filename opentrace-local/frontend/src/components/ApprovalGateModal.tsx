import React, { useState } from 'react';
import { ScanPlan, ScanPlanItem } from '../types';
import { ShieldAlert, AlertTriangle, Check, X, ExternalLink, Globe } from 'lucide-react';

interface ApprovalGateModalProps {
  plan: ScanPlan;
  isOpen: boolean;
  onClose: () => void;
  onApprove: (selectedStepIds: string[], confirmedLawful: boolean) => void;
  isExecuting?: boolean;
}

export const ApprovalGateModal: React.FC<ApprovalGateModalProps> = ({
  plan,
  isOpen,
  onClose,
  onApprove,
  isExecuting = false,
}) => {
  const [selectedStepIds, setSelectedStepIds] = useState<string[]>(
    plan.steps.map((s) => s.id)
  );
  const [confirmedLawful, setConfirmedLawful] = useState<boolean>(false);

  if (!isOpen) return null;

  const toggleStep = (stepId: string) => {
    setSelectedStepIds((prev) =>
      prev.includes(stepId) ? prev.filter((id) => id !== stepId) : [...prev, stepId]
    );
  };

  const handleApprove = () => {
    if (!confirmedLawful) return;
    onApprove(selectedStepIds, confirmedLawful);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
      <div className="w-full max-w-2xl rounded-2xl bg-slate-900 border border-slate-700 shadow-2xl p-6 overflow-hidden max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-800">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500/10 text-amber-400 border border-amber-500/20">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-lg font-bold text-slate-100">External Scan Approval Gate</h3>
              <p className="text-xs text-slate-400">Review outbound API queries and privacy warnings</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content Body */}
        <div className="py-4 overflow-y-auto space-y-4 flex-1">
          {plan.warnings.length > 0 && (
            <div className="rounded-xl bg-amber-500/10 border border-amber-500/20 p-3 text-xs text-amber-300 flex items-start gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
              <div>
                {plan.warnings.map((w, idx) => (
                  <p key={idx}>{w}</p>
                ))}
              </div>
            </div>
          )}

          <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
            Proposed Execution Steps ({selectedStepIds.length} of {plan.steps.length} selected)
          </h4>

          <div className="space-y-2">
            {plan.steps.map((step: ScanPlanItem) => {
              const isChecked = selectedStepIds.includes(step.id);
              return (
                <div
                  key={step.id}
                  onClick={() => toggleStep(step.id)}
                  className={`p-3 rounded-xl border transition-all cursor-pointer ${
                    isChecked
                      ? 'border-sky-500/40 bg-sky-500/5'
                      : 'border-slate-800 bg-slate-950/40 opacity-60'
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <input
                        type="checkbox"
                        checked={isChecked}
                        onChange={() => {}}
                        className="mt-1 h-4 w-4 rounded border-slate-700 bg-slate-800 text-sky-500 focus:ring-sky-500"
                      />
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-semibold text-slate-100">{step.name}</span>
                          <span className="text-[10px] px-2 py-0.5 rounded bg-slate-800 text-slate-300 font-mono">
                            {step.indicator_type}: {step.indicator_masked}
                          </span>
                        </div>
                        <p className="text-xs text-slate-400 mt-0.5">{step.relevance_reason}</p>
                      </div>
                    </div>
                    <span className="text-[10px] text-slate-500 font-mono whitespace-nowrap">
                      ~{step.expected_requests} req
                    </span>
                  </div>

                  {/* Warning tags */}
                  {(step.visibility_warning || step.third_party_sharing_warning) && (
                    <div className="mt-2 pt-2 border-t border-slate-800/60 text-[11px] text-amber-400/90 space-y-1">
                      {step.visibility_warning && <p>⚠️ {step.visibility_warning}</p>}
                      {step.third_party_sharing_warning && <p>⚠️ {step.third_party_sharing_warning}</p>}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Lawful Basis Confirmation Checkbox */}
          <div className="rounded-xl bg-slate-950/60 border border-slate-800 p-4">
            <label className="flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={confirmedLawful}
                onChange={(e) => setConfirmedLawful(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-slate-700 bg-slate-800 text-sky-500 focus:ring-sky-500"
              />
              <span className="text-xs text-slate-300 leading-relaxed">
                I confirm this investigation is conducted under lawful basis (scam evidence collection,
                authorized security research, CTF, or journalism) and adheres to the{' '}
                <strong className="text-slate-100">anti-stalking and privacy boundaries</strong>.
              </span>
            </label>
          </div>
        </div>

        {/* Footer Actions */}
        <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-800">
          <button
            onClick={onClose}
            disabled={isExecuting}
            className="px-4 py-2 text-sm font-medium text-slate-400 hover:text-white transition-colors"
          >
            Cancel
          </button>
          <button
            onClick={handleApprove}
            disabled={!confirmedLawful || selectedStepIds.length === 0 || isExecuting}
            className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 to-indigo-600 px-5 py-2 text-sm font-semibold text-white shadow-lg shadow-sky-500/25 transition-all hover:opacity-95 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {isExecuting ? (
              <>
                <div className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent"></div>
                <span>Executing Approved Scan...</span>
              </>
            ) : (
              <>
                <Check className="h-4 w-4" />
                <span>Approve & Run ({selectedStepIds.length} Steps)</span>
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};
