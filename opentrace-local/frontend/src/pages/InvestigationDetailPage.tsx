import React, { useState, useEffect } from 'react';
import { Investigation, Indicator, Finding, ScanPlan, ScanMode, CorrelationGraph } from '../types';
import { apiClient } from '../api/client';
import { ScanModeSelector } from '../components/ScanModeSelector';
import { ApprovalGateModal } from '../components/ApprovalGateModal';
import { FindingCard } from '../components/FindingCard';
import { EvidenceGraphView } from '../components/EvidenceGraphView';
import { ScamEvidencePackModal } from '../components/ScamEvidencePackModal';
import {
  ArrowLeft,
  Plus,
  Play,
  Share2,
  FileText,
  Download,
  Target,
  Sparkles,
  Trash2,
} from 'lucide-react';

import { HumanVerificationPanel } from '../components/HumanVerificationPanel';
import { Challenge } from '../types';

interface InvestigationDetailPageProps {
  investigationId: string;
  onBack: () => void;
}

export const InvestigationDetailPage: React.FC<InvestigationDetailPageProps> = ({
  investigationId,
  onBack,
}) => {
  const [investigation, setInvestigation] = useState<Investigation | null>(null);
  const [indicators, setIndicators] = useState<Indicator[]>([]);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [graph, setGraph] = useState<CorrelationGraph | null>(null);
  const [challenges, setChallenges] = useState<Challenge[]>([]);
  const [activeTab, setActiveTab] = useState<'indicators' | 'scans' | 'findings' | 'graph'>('scans');

  // Scan Plan & Mode
  const [scanMode, setScanMode] = useState<ScanMode>('Offline evidence analysis');
  const [scanPlan, setScanPlan] = useState<ScanPlan | null>(null);
  const [loadingPlan, setLoadingPlan] = useState<boolean>(false);
  const [isScanning, setIsScanning] = useState<boolean>(false);

  // Modals
  const [showApprovalModal, setShowApprovalModal] = useState<boolean>(false);
  const [showScamPackModal, setShowScamPackModal] = useState<boolean>(false);

  // New Indicator Form
  const [newIndicatorRaw, setNewIndicatorRaw] = useState<string>('');
  const [addingIndicator, setAddingIndicator] = useState<boolean>(false);

  const refreshAllData = async () => {
    try {
      const [inv, inds, finds, gr, chs] = await Promise.all([
        apiClient.getInvestigation(investigationId),
        apiClient.getIndicators(investigationId),
        apiClient.getFindings(investigationId),
        apiClient.getGraph(investigationId),
        apiClient.getChallenges(investigationId),
      ]);
      setInvestigation(inv);
      setIndicators(inds);
      setFindings(finds);
      setGraph(gr);
      setChallenges(chs);
    } catch (err) {
      console.error('Failed to load investigation details:', err);
    }
  };

  useEffect(() => {
    refreshAllData();
  }, [investigationId]);

  // Fetch scan plan whenever mode or indicators change
  useEffect(() => {
    if (indicators.length > 0) {
      setLoadingPlan(true);
      apiClient
        .getScanPlan(investigationId, scanMode)
        .then((plan) => setScanPlan(plan))
        .catch((err) => console.error('Failed to generate scan plan:', err))
        .finally(() => setLoadingPlan(false));
    } else {
      setScanPlan(null);
    }
  }, [investigationId, scanMode, indicators.length]);

  const handleAddIndicator = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newIndicatorRaw.trim()) return;

    try {
      setAddingIndicator(true);
      await apiClient.addIndicator(investigationId, {
        raw_value: newIndicatorRaw.trim(),
      });
      setNewIndicatorRaw('');
      await refreshAllData();
    } catch (err) {
      console.error('Failed to add clue:', err);
    } finally {
      setAddingIndicator(false);
    }
  };

  const handleDeleteIndicator = async (indicatorId: string) => {
    try {
      await apiClient.deleteIndicator(investigationId, indicatorId);
      await refreshAllData();
    } catch (err) {
      console.error('Failed to delete indicator:', err);
    }
  };

  const handleTriggerScan = () => {
    if (!scanPlan) return;
    if (scanPlan.requires_approval) {
      setShowApprovalModal(true);
    } else {
      // Execute offline or local scan directly
      executeScanSteps(scanPlan.steps.map((s) => s.id), false);
    }
  };

  const executeScanSteps = async (stepIds: string[], confirmedLawful: boolean) => {
    try {
      setIsScanning(true);
      await apiClient.executeScan(investigationId, {
        scan_mode: scanMode,
        approved_step_ids: stepIds,
        confirmed_lawful_authorization: confirmedLawful,
      });
      setShowApprovalModal(false);
      await refreshAllData();
      setActiveTab('findings');
    } catch (err) {
      console.error('Scan execution failed:', err);
    } finally {
      setIsScanning(false);
    }
  };

  if (!investigation) {
    return <div className="py-20 text-center text-slate-400 text-sm">Loading case data...</div>;
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Top Breadcrumb & Actions Bar */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-slate-800">
        <div className="flex items-center gap-3">
          <button
            onClick={onBack}
            className="p-2 rounded-xl bg-slate-900 border border-slate-800 text-slate-400 hover:text-white hover:border-slate-700 transition-colors"
          >
            <ArrowLeft className="h-4 w-4" />
          </button>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold text-slate-100">{investigation.name}</h1>
              <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-sky-500/10 text-sky-400 border border-sky-500/20">
                {investigation.purpose.replace(/_/g, ' ')}
              </span>
            </div>
            <p className="text-xs text-slate-400">Case ID: {investigation.id} | Local SQLite/MongoDB Container</p>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowScamPackModal(true)}
            className="flex items-center gap-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 px-3.5 py-2 text-xs font-semibold text-slate-200 border border-slate-700 transition-colors"
          >
            <FileText className="h-4 w-4 text-sky-400" />
            <span>Scam Evidence Pack</span>
          </button>
          <a
            href={apiClient.getHtmlReportUrl(investigationId)}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 px-3.5 py-2 text-xs font-semibold text-slate-200 border border-slate-700 transition-colors"
          >
            <Download className="h-4 w-4 text-emerald-400" />
            <span>HTML Report</span>
          </a>
        </div>
      </div>

      {/* Human Verification Panel (rendered when pending CAPTCHA challenges exist) */}
      <HumanVerificationPanel
        investigationId={investigationId}
        challenges={challenges}
        onChallengeUpdated={refreshAllData}
      />

      {/* Tabs Navigation */}
      <div className="flex items-center gap-2 border-b border-slate-800 pb-1">
        <button
          onClick={() => setActiveTab('scans')}
          className={`flex items-center gap-2 px-4 py-2 text-xs font-semibold rounded-lg transition-colors ${
            activeTab === 'scans'
              ? 'bg-sky-500/10 text-sky-400 border border-sky-500/20'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          <Play className="h-3.5 w-3.5" />
          <span>Investigation Scanner</span>
        </button>
        <button
          onClick={() => setActiveTab('indicators')}
          className={`flex items-center gap-2 px-4 py-2 text-xs font-semibold rounded-lg transition-colors ${
            activeTab === 'indicators'
              ? 'bg-sky-500/10 text-sky-400 border border-sky-500/20'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          <Target className="h-3.5 w-3.5" />
          <span>Clues & Indicators ({indicators.length})</span>
        </button>
        <button
          onClick={() => setActiveTab('findings')}
          className={`flex items-center gap-2 px-4 py-2 text-xs font-semibold rounded-lg transition-colors ${
            activeTab === 'findings'
              ? 'bg-sky-500/10 text-sky-400 border border-sky-500/20'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          <Sparkles className="h-3.5 w-3.5" />
          <span>Findings Board ({findings.length})</span>
        </button>
        <button
          onClick={() => setActiveTab('graph')}
          className={`flex items-center gap-2 px-4 py-2 text-xs font-semibold rounded-lg transition-colors ${
            activeTab === 'graph'
              ? 'bg-sky-500/10 text-sky-400 border border-sky-500/20'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          <Share2 className="h-3.5 w-3.5" />
          <span>Correlation Graph</span>
        </button>
      </div>

      {/* Tab 1: Investigation Scanner */}
      {activeTab === 'scans' && (
        <div className="space-y-6">
          {/* Quick Clue Add Bar */}
          <form onSubmit={handleAddIndicator} className="flex gap-2">
            <input
              type="text"
              placeholder="Add clue: @handle, URL, email, domain, phone, UPI, or crypto address..."
              value={newIndicatorRaw}
              onChange={(e) => setNewIndicatorRaw(e.target.value)}
              className="flex-1 rounded-xl bg-slate-900 border border-slate-800 px-4 py-2.5 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none font-mono"
            />
            <button
              type="submit"
              disabled={!newIndicatorRaw.trim() || addingIndicator}
              className="flex items-center gap-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 px-4 py-2.5 text-xs font-semibold text-sky-400 border border-slate-700 disabled:opacity-50"
            >
              <Plus className="h-4 w-4" />
              <span>Add Clue</span>
            </button>
          </form>

          {/* 3-Tier Scan Mode Selector */}
          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
              Select Investigation Scan Mode
            </h3>
            <ScanModeSelector
              selectedMode={scanMode}
              onSelectMode={setScanMode}
              disabled={isScanning}
            />
          </div>

          {/* Proposed Scan Plan Summary */}
          {loadingPlan ? (
            <div className="p-8 text-center text-xs text-slate-400">Evaluating relevant tools...</div>
          ) : scanPlan ? (
            <div className="p-5 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h4 className="text-sm font-bold text-slate-100">
                    Proposed Plan: {scanPlan.total_steps} Steps ({scanPlan.scan_mode})
                  </h4>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Estimated duration: ~{scanPlan.estimated_duration_seconds}s
                  </p>
                </div>

                <button
                  onClick={handleTriggerScan}
                  disabled={scanPlan.total_steps === 0 || isScanning}
                  className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 to-indigo-600 px-5 py-2.5 text-xs font-bold text-white shadow-lg shadow-sky-500/20 hover:opacity-95 disabled:opacity-40"
                >
                  {isScanning ? (
                    <>
                      <div className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
                      <span>Scanning...</span>
                    </>
                  ) : (
                    <>
                      <Play className="h-4 w-4" />
                      <span>{scanPlan.requires_approval ? 'Review & Approve Scan' : 'Run Scan'}</span>
                    </>
                  )}
                </button>
              </div>

              {/* Step list preview */}
              <div className="space-y-2">
                {scanPlan.steps.map((s) => (
                  <div
                    key={s.id}
                    className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 text-xs flex items-center justify-between"
                  >
                    <div className="flex items-center gap-3">
                      <span className="font-semibold text-slate-200">{s.name}</span>
                      <span className="text-[10px] px-2 py-0.5 rounded bg-slate-800 text-slate-400 font-mono">
                        {s.indicator_type}: {s.indicator_masked}
                      </span>
                    </div>
                    <span className="text-[11px] text-slate-500">{s.relevance_reason}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="p-8 text-center text-xs text-slate-400 border border-dashed border-slate-800 rounded-xl">
              Add at least one clue above to plan an investigative scan.
            </div>
          )}
        </div>
      )}

      {/* Tab 2: Clues & Indicators */}
      {activeTab === 'indicators' && (
        <div className="space-y-4">
          <form onSubmit={handleAddIndicator} className="flex gap-2">
            <input
              type="text"
              placeholder="Add username, URL, email, domain, phone, UPI string, or hash..."
              value={newIndicatorRaw}
              onChange={(e) => setNewIndicatorRaw(e.target.value)}
              className="flex-1 rounded-xl bg-slate-900 border border-slate-800 px-4 py-2.5 text-xs text-slate-100 font-mono focus:border-sky-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={!newIndicatorRaw.trim() || addingIndicator}
              className="flex items-center gap-1.5 rounded-xl bg-sky-600 hover:bg-sky-500 px-4 py-2.5 text-xs font-semibold text-white disabled:opacity-50"
            >
              <Plus className="h-4 w-4" />
              <span>Add Clue</span>
            </button>
          </form>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {indicators.map((ind) => (
              <div
                key={ind.id}
                className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 flex items-center justify-between"
              >
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-[10px] uppercase font-bold px-2 py-0.5 rounded bg-slate-800 text-sky-400">
                      {ind.type}
                    </span>
                    <span className="text-[11px] text-slate-500 font-mono">
                      SHA: {ind.value_hash.slice(0, 10)}...
                    </span>
                  </div>
                  <p className="text-sm font-semibold text-slate-100 font-mono break-all">
                    {ind.normalized_value}
                  </p>
                </div>
                <button
                  onClick={() => handleDeleteIndicator(ind.id)}
                  className="p-1.5 text-slate-500 hover:text-rose-400 transition-colors"
                  title="Delete Clue"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Tab 3: Findings Board */}
      {activeTab === 'findings' && (
        <div className="space-y-4">
          {findings.length === 0 ? (
            <div className="p-12 text-center text-xs text-slate-400 border border-dashed border-slate-800 rounded-xl">
              No findings recorded yet. Run a scan from the Investigation Scanner tab.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {findings.map((f) => (
                <FindingCard key={f.id} finding={f} />
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 4: Correlation Graph */}
      {activeTab === 'graph' && graph && <EvidenceGraphView graph={graph} />}

      {/* Modals */}
      {scanPlan && (
        <ApprovalGateModal
          plan={scanPlan}
          isOpen={showApprovalModal}
          onClose={() => setShowApprovalModal(false)}
          onApprove={executeScanSteps}
          isExecuting={isScanning}
        />
      )}

      <ScamEvidencePackModal
        investigationId={investigationId}
        isOpen={showScamPackModal}
        onClose={() => setShowScamPackModal(false)}
      />
    </div>
  );
};
