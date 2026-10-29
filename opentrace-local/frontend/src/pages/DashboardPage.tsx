import React, { useState, useEffect } from 'react';
import { Investigation } from '../types';
import { apiClient } from '../api/client';
import { Plus, Shield, FolderOpen, Trash2, Calendar, Target, Sparkles, AlertCircle } from 'lucide-react';

interface DashboardPageProps {
  onSelectInvestigation: (id: string) => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({ onSelectInvestigation }) => {
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [showCreateModal, setShowCreateModal] = useState<boolean>(false);

  // Form State
  const [name, setName] = useState<string>('');
  const [purpose, setPurpose] = useState<string>('scam_evidence_collection');
  const [rawClue, setRawClue] = useState<string>('');
  const [authAcknowledged, setAuthAcknowledged] = useState<boolean>(false);
  const [creating, setCreating] = useState<boolean>(false);

  const fetchInvestigations = async () => {
    try {
      setLoading(true);
      const data = await apiClient.getInvestigations();
      setInvestigations(data);
    } catch (err) {
      console.error('Failed to load investigations:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchInvestigations();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !authAcknowledged) return;

    try {
      setCreating(true);
      const initialIndicators = rawClue.trim()
        ? [{ type: '', raw_value: rawClue.trim(), notes: 'Initial target clue' }]
        : [];

      const newInv = await apiClient.createInvestigation({
        name: name.trim(),
        purpose,
        authorization_acknowledged: authAcknowledged,
        initial_indicators: initialIndicators,
      });

      setShowCreateModal(false);
      setName('');
      setRawClue('');
      setAuthAcknowledged(false);
      onSelectInvestigation(newInv.id);
    } catch (err) {
      console.error('Failed to create investigation:', err);
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (confirm('Are you sure you want to permanently delete this investigation and all its evidence?')) {
      try {
        await apiClient.deleteInvestigation(id);
        fetchInvestigations();
      } catch (err) {
        console.error('Failed to delete investigation:', err);
      }
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* Header Banner */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-6 border-b border-slate-800">
        <div>
          <h1 className="text-2xl font-bold text-slate-100 tracking-tight">Active Cases & Investigations</h1>
          <p className="text-sm text-slate-400 mt-1">
            Local-first scam evidence collection, research cases, and fraud incident files.
          </p>
        </div>
        <button
          onClick={() => setShowCreateModal(true)}
          className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 to-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-lg shadow-sky-500/20 hover:opacity-95 transition-all"
        >
          <Plus className="h-4 w-4" />
          <span>New Investigation</span>
        </button>
      </div>

      {/* Case Grid */}
      {loading ? (
        <div className="py-20 text-center text-slate-400 text-sm">Loading local cases...</div>
      ) : investigations.length === 0 ? (
        <div className="py-16 text-center border border-dashed border-slate-800 rounded-2xl bg-slate-900/30 my-8">
          <Shield className="h-12 w-12 text-slate-600 mx-auto mb-3" />
          <h3 className="text-base font-semibold text-slate-200">No Active Investigations</h3>
          <p className="text-xs text-slate-400 max-w-md mx-auto mt-1 mb-4">
            Start a new case by providing a username, email, phone number, URL, crypto address, or image.
          </p>
          <button
            onClick={() => setShowCreateModal(true)}
            className="rounded-xl bg-slate-800 hover:bg-slate-700 px-4 py-2 text-xs font-semibold text-sky-400 border border-slate-700"
          >
            Create First Case
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5 my-8">
          {investigations.map((inv) => (
            <div
              key={inv.id}
              onClick={() => onSelectInvestigation(inv.id)}
              className="p-5 rounded-2xl border border-slate-800 bg-slate-900/60 hover:border-sky-500/40 transition-all cursor-pointer shadow-lg shadow-black/30 group flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between gap-2 mb-3">
                  <span className="text-[10px] font-bold tracking-wider uppercase px-2.5 py-0.5 rounded-full bg-sky-500/10 text-sky-400 border border-sky-500/20">
                    {inv.purpose.replace(/_/g, ' ')}
                  </span>
                  <button
                    onClick={(e) => handleDelete(inv.id, e)}
                    className="p-1 rounded text-slate-500 hover:text-rose-400 hover:bg-slate-800 opacity-0 group-hover:opacity-100 transition-opacity"
                    title="Permanently Delete"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
                <h3 className="text-base font-bold text-slate-100 group-hover:text-sky-300 transition-colors">
                  {inv.name}
                </h3>
              </div>

              <div className="mt-6 pt-4 border-t border-slate-800/80 flex items-center justify-between text-xs text-slate-400">
                <div className="flex items-center gap-3">
                  <span className="flex items-center gap-1">
                    <Target className="h-3.5 w-3.5 text-slate-500" />
                    <strong>{inv.indicators_count}</strong> Clues
                  </span>
                  <span className="flex items-center gap-1">
                    <Sparkles className="h-3.5 w-3.5 text-slate-500" />
                    <strong>{inv.findings_count}</strong> Findings
                  </span>
                </div>
                <span className="text-[11px] text-slate-500 font-mono">
                  {new Date(inv.created_at).toLocaleDateString()}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* New Investigation Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-lg rounded-2xl bg-slate-900 border border-slate-700 shadow-2xl p-6">
            <h3 className="text-lg font-bold text-slate-100 mb-1">Create New Investigation</h3>
            <p className="text-xs text-slate-400 mb-4">Initialize a local evidence container for your case.</p>

            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Case Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Telegram Crypto Phish Incident #402"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full rounded-xl bg-slate-950 border border-slate-800 p-2.5 text-sm text-slate-100 focus:border-sky-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Investigation Purpose</label>
                <select
                  value={purpose}
                  onChange={(e) => setPurpose(e.target.value)}
                  className="w-full rounded-xl bg-slate-950 border border-slate-800 p-2.5 text-sm text-slate-100 focus:border-sky-500 focus:outline-none"
                >
                  <option value="scam_evidence_collection">Scam Evidence Collection</option>
                  <option value="fraud_reporting">Fraud Reporting</option>
                  <option value="security_research">Authorized Security Research</option>
                  <option value="journalism">Journalism & Public Interest</option>
                  <option value="ctf_education">CTF & Educational</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Initial Clue / Target Indicator (Optional)
                </label>
                <input
                  type="text"
                  placeholder="Username, URL, Email, Phone, UPI, Domain, or Hash"
                  value={rawClue}
                  onChange={(e) => setRawClue(e.target.value)}
                  className="w-full rounded-xl bg-slate-950 border border-slate-800 p-2.5 text-sm text-slate-100 focus:border-sky-500 focus:outline-none font-mono"
                />
                <p className="text-[11px] text-slate-500 mt-1">
                  Indicator type is automatically recognized and normalized safely.
                </p>
              </div>

              {/* Lawful Authorization Gate Checkbox */}
              <div className="rounded-xl bg-slate-950/80 border border-slate-800 p-3">
                <label className="flex items-start gap-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={authAcknowledged}
                    onChange={(e) => setAuthAcknowledged(e.target.checked)}
                    className="mt-0.5 h-4 w-4 rounded border-slate-700 bg-slate-800 text-sky-500 focus:ring-sky-500"
                  />
                  <span className="text-xs text-slate-300">
                    I confirm this investigation adheres to lawful public-source boundaries and anti-stalking rules.
                  </span>
                </label>
              </div>

              <div className="flex items-center justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 text-xs font-medium text-slate-400 hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!name.trim() || !authAcknowledged || creating}
                  className="rounded-xl bg-gradient-to-r from-sky-500 to-indigo-600 px-5 py-2 text-xs font-semibold text-white disabled:opacity-40"
                >
                  {creating ? 'Creating...' : 'Create Case'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
