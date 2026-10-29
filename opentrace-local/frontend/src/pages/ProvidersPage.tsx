import React, { useState, useEffect } from 'react';
import { ProviderMetadata } from '../types';
import { apiClient } from '../api/client';
import { Cpu, Globe, HardDrive, CheckCircle2, XCircle, AlertTriangle, ExternalLink, ShieldCheck, RefreshCw } from 'lucide-react';

export const ProvidersPage: React.FC = () => {
  const [providers, setProviders] = useState<ProviderMetadata[]>([]);
  const [loading, setLoading] = useState<boolean>(true);

  const fetchProviders = async () => {
    try {
      setLoading(true);
      const data = await apiClient.getProviders();
      setProviders(data);
    } catch (err) {
      console.error('Failed to load providers:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProviders();
  }, []);

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'available':
      case 'configured':
        return (
          <span className="flex items-center gap-1 text-[11px] font-semibold text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-2.5 py-0.5 rounded-full">
            <CheckCircle2 className="h-3 w-3" />
            {status.toUpperCase()}
          </span>
        );
      case 'not_configured':
        return (
          <span className="flex items-center gap-1 text-[11px] font-semibold text-slate-400 bg-slate-800 border border-slate-700 px-2.5 py-0.5 rounded-full">
            <XCircle className="h-3 w-3" />
            NOT CONFIGURED
          </span>
        );
      case 'rate_limited':
        return (
          <span className="flex items-center gap-1 text-[11px] font-semibold text-amber-400 bg-amber-500/10 border border-amber-500/20 px-2.5 py-0.5 rounded-full">
            <AlertTriangle className="h-3 w-3" />
            RATE LIMITED
          </span>
        );
      default:
        return (
          <span className="text-[11px] font-semibold text-slate-400 bg-slate-800 px-2.5 py-0.5 rounded-full">
            {status.toUpperCase()}
          </span>
        );
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between pb-6 border-b border-slate-800">
        <div>
          <h1 className="text-2xl font-bold text-slate-100 tracking-tight">OSINT Tools & API Providers</h1>
          <p className="text-sm text-slate-400 mt-1">
            Dynamic capability matrix and runtime health status for all implemented adapters.
          </p>
        </div>
        <button
          onClick={fetchProviders}
          className="flex items-center gap-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 px-3.5 py-2 text-xs font-semibold text-sky-400 border border-slate-700"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          <span>Refresh Status</span>
        </button>
      </div>

      {/* Providers Table */}
      {loading ? (
        <div className="py-20 text-center text-xs text-slate-400">Inspecting tool statuses...</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {providers.map((p) => (
            <div
              key={p.id}
              className="p-5 rounded-2xl border border-slate-800 bg-slate-900/60 flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2">
                    {p.is_network_enabled ? (
                      <Globe className="h-4 w-4 text-sky-400" />
                    ) : (
                      <HardDrive className="h-4 w-4 text-emerald-400" />
                    )}
                    <h3 className="text-base font-bold text-slate-100">{p.name}</h3>
                  </div>
                  {getStatusBadge(p.status)}
                </div>

                <div className="flex flex-wrap gap-1.5 mb-3">
                  {p.supported_indicators.map((ind) => (
                    <span
                      key={ind}
                      className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300"
                    >
                      {ind}
                    </span>
                  ))}
                </div>

                <p className="text-xs text-slate-400 mb-3">{p.privacy_notes}</p>
              </div>

              <div className="pt-3 border-t border-slate-800/80 text-[11px] text-slate-500 space-y-1">
                <div className="flex items-center justify-between">
                  <span>Category: {p.category}</span>
                  <span>{p.is_network_enabled ? 'Network Enabled' : '100% Offline'}</span>
                </div>
                <div className="text-slate-400">{p.free_tier_status}</div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
