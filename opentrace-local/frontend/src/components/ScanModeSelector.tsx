import React from 'react';
import { ScanMode } from '../types';
import { HardDrive, Terminal, Globe, Lock, ShieldCheck, AlertTriangle } from 'lucide-react';

interface ScanModeSelectorProps {
  selectedMode: ScanMode;
  onSelectMode: (mode: ScanMode) => void;
  disabled?: boolean;
}

export const ScanModeSelector: React.FC<ScanModeSelectorProps> = ({
  selectedMode,
  onSelectMode,
  disabled = false,
}) => {
  const modes: Array<{
    mode: ScanMode;
    title: string;
    description: string;
    network: string;
    icon: React.ReactNode;
    badgeColor: string;
    borderActive: string;
  }> = [
    {
      mode: 'Offline evidence analysis',
      title: 'Offline evidence analysis',
      description: 'Zero network traffic. Local file parsing, EXIF, and SHA-256 metadata extraction via ExifTool.',
      network: 'Zero Outgoing Network',
      icon: <HardDrive className="h-5 w-5 text-emerald-400" />,
      badgeColor: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20',
      borderActive: 'border-emerald-500 bg-emerald-500/5',
    },
    {
      mode: 'Local-tools scan',
      title: 'Local-tools scan',
      description: 'Local binaries (Sherlock, Maigret) query public social profiles directly. 1 target per scan, zero wordlists.',
      network: 'Local Binary -> Public Web',
      icon: <Terminal className="h-5 w-5 text-sky-400" />,
      badgeColor: 'bg-sky-500/10 text-sky-400 border-sky-500/20',
      borderActive: 'border-sky-500 bg-sky-500/5',
    },
    {
      mode: 'Approved external scan',
      title: 'Approved external scan',
      description: 'Registered API providers (Wayback, VirusTotal, URLScan). Requires explicit interactive approval.',
      network: 'Authorized External APIs',
      icon: <Globe className="h-5 w-5 text-amber-400" />,
      badgeColor: 'bg-amber-500/10 text-amber-400 border-amber-500/20',
      borderActive: 'border-amber-500 bg-amber-500/5',
    },
  ];

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4 my-4">
      {modes.map((m) => {
        const isSelected = selectedMode === m.mode;
        return (
          <div
            key={m.mode}
            onClick={() => !disabled && onSelectMode(m.mode)}
            className={`p-4 rounded-xl border transition-all cursor-pointer ${
              isSelected
                ? `${m.borderActive} shadow-lg shadow-black/40`
                : 'border-slate-800 bg-slate-900/60 hover:border-slate-700'
            } ${disabled ? 'opacity-50 cursor-not-allowed' : ''}`}
          >
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2">
                {m.icon}
                <h4 className="font-semibold text-sm text-slate-100">{m.title}</h4>
              </div>
              <span className={`text-[10px] px-2 py-0.5 rounded-full border font-medium ${m.badgeColor}`}>
                {m.network}
              </span>
            </div>
            <p className="text-xs text-slate-400 leading-relaxed">{m.description}</p>
          </div>
        );
      })}
    </div>
  );
};
