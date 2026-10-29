import React, { useState } from 'react';
import { Copy, Check, Download, FileText, X, AlertTriangle, ShieldCheck } from 'lucide-react';
import { apiClient } from '../api/client';

interface ScamEvidencePackModalProps {
  investigationId: string;
  isOpen: boolean;
  onClose: () => void;
}

export const ScamEvidencePackModal: React.FC<ScamEvidencePackModalProps> = ({
  investigationId,
  isOpen,
  onClose,
}) => {
  const [packData, setPackData] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [copied, setCopied] = useState<boolean>(false);

  React.useEffect(() => {
    if (isOpen) {
      setLoading(true);
      apiClient
        .getScamEvidencePack(investigationId)
        .then((data) => setPackData(data))
        .catch((err) => console.error(err))
        .finally(() => setLoading(false));
    }
  }, [isOpen, investigationId]);

  if (!isOpen) return null;

  const handleCopyReport = () => {
    if (!packData) return;
    navigator.clipboard.writeText(packData.abuse_report_template || '');
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
      <div className="w-full max-w-3xl rounded-2xl bg-slate-900 border border-slate-700 shadow-2xl p-6 overflow-hidden max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-800">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-tr from-sky-600 to-indigo-600 text-white">
              <FileText className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-lg font-bold text-slate-100">Scam Evidence Pack</h3>
              <p className="text-xs text-slate-400">Structured cybercrime & platform abuse reporting bundle</p>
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
          {loading ? (
            <div className="py-12 text-center text-slate-400 text-sm">
              Generating Scam Evidence Pack...
            </div>
          ) : packData ? (
            <>
              {/* Summary Stats */}
              <div className="grid grid-cols-3 gap-3">
                <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800">
                  <span className="text-[11px] text-slate-400">Corroborated</span>
                  <p className="text-lg font-bold text-emerald-400">
                    {packData.findings_summary?.corroborated || 0}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800">
                  <span className="text-[11px] text-slate-400">Observed Leads</span>
                  <p className="text-lg font-bold text-sky-400">
                    {packData.findings_summary?.observed || 0}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800">
                  <span className="text-[11px] text-slate-400">Possible Leads</span>
                  <p className="text-lg font-bold text-amber-400">
                    {packData.findings_summary?.possible_leads || 0}
                  </p>
                </div>
              </div>

              {/* UPI Evidence Text */}
              {packData.upi_records_for_cybercrime_complaint?.length > 0 && (
                <div className="p-4 rounded-xl bg-indigo-500/10 border border-indigo-500/20">
                  <h4 className="text-xs font-bold text-indigo-300 uppercase tracking-wider mb-1">
                    UPI / Payment Text for Official Reporting
                  </h4>
                  <p className="text-xs text-slate-300">
                    {packData.upi_records_for_cybercrime_complaint.join(', ')}
                  </p>
                  <span className="text-[10px] text-slate-400 mt-1 block">
                    (Preserved as text evidence. Bank KYC retrieval not performed).
                  </span>
                </div>
              )}

              {/* Abuse Report Template */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
                    Official Incident / Abuse Complaint Text
                  </h4>
                  <button
                    onClick={handleCopyReport}
                    className="flex items-center gap-1.5 text-xs text-sky-400 hover:text-sky-300"
                  >
                    {copied ? (
                      <>
                        <Check className="h-3.5 w-3.5" />
                        <span>Copied!</span>
                      </>
                    ) : (
                      <>
                        <Copy className="h-3.5 w-3.5" />
                        <span>Copy Text</span>
                      </>
                    )}
                  </button>
                </div>
                <textarea
                  readOnly
                  value={packData.abuse_report_template}
                  rows={6}
                  className="w-full rounded-xl bg-slate-950 border border-slate-800 p-3 text-xs font-mono text-slate-300 focus:outline-none"
                />
              </div>

              {/* Timeline preview */}
              <div>
                <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">
                  Chronological Evidence Timeline ({packData.timeline?.length || 0} Events)
                </h4>
                <div className="space-y-2 max-h-44 overflow-y-auto">
                  {packData.timeline?.map((item: any, idx: number) => (
                    <div
                      key={idx}
                      className="p-2.5 rounded-lg bg-slate-950/40 border border-slate-800 text-xs flex items-center justify-between"
                    >
                      <span className="text-slate-200">{item.event}</span>
                      <span className="text-[10px] text-slate-500 font-mono">
                        {item.confidence}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <div className="text-rose-400 text-xs">Failed to load evidence pack.</div>
          )}
        </div>

        {/* Footer with Download Actions */}
        <div className="flex items-center justify-between pt-4 border-t border-slate-800">
          <div className="flex items-center gap-2">
            <a
              href={apiClient.getHtmlReportUrl(investigationId)}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
            >
              <Download className="h-3.5 w-3.5" />
              <span>HTML Report</span>
            </a>
            <a
              href={apiClient.getJsonExportUrl(investigationId)}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
            >
              <Download className="h-3.5 w-3.5" />
              <span>JSON Bundle</span>
            </a>
          </div>
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-lg bg-slate-800 text-xs font-medium text-slate-300 hover:text-white"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
