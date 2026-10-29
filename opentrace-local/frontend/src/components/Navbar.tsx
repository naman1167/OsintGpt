import React from 'react';
import { Shield, ShieldAlert, Cpu, Database, FileText, CheckCircle2 } from 'lucide-react';

interface NavbarProps {
  activeTab: 'dashboard' | 'providers' | 'investigation';
  setActiveTab: (tab: 'dashboard' | 'providers') => void;
  currentInvestigationName?: string;
}

export const Navbar: React.FC<NavbarProps> = ({
  activeTab,
  setActiveTab,
  currentInvestigationName,
}) => {
  return (
    <header className="sticky top-0 z-40 w-full border-b border-slate-800/80 bg-[#0B0F19]/90 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        {/* Brand Logo & Name */}
        <div className="flex items-center gap-3 cursor-pointer" onClick={() => setActiveTab('dashboard')}>
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-tr from-sky-600 to-indigo-600 shadow-md shadow-sky-500/20">
            <Shield className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-lg font-bold tracking-tight text-white">OpenTrace</span>
              <span className="rounded bg-sky-500/10 px-1.5 py-0.5 text-xs font-semibold text-sky-400 border border-sky-500/20">
                LOCAL
              </span>
            </div>
            <p className="text-[11px] text-slate-400">Privacy-Preserving OSINT Assistant</p>
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav className="flex items-center gap-1 sm:gap-2">
          <button
            onClick={() => setActiveTab('dashboard')}
            className={`flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
              activeTab === 'dashboard' || activeTab === 'investigation'
                ? 'bg-slate-800 text-sky-400'
                : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
            }`}
          >
            <Database className="h-4 w-4" />
            <span>Cases</span>
          </button>

          <button
            onClick={() => setActiveTab('providers')}
            className={`flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
              activeTab === 'providers'
                ? 'bg-slate-800 text-sky-400'
                : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200'
            }`}
          >
            <Cpu className="h-4 w-4" />
            <span>Tools & Providers</span>
          </button>
        </nav>

        {/* Security & Local Binding Indicator */}
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1.5 rounded-full bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-400 border border-emerald-500/20">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse"></span>
            <span>127.0.0.1 (Offline Capable)</span>
          </div>
        </div>
      </div>
    </header>
  );
};
