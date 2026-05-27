import React, { useState, useEffect } from 'react';
import { 
  HardDrive, Plus, RefreshCw, Trash2, Edit2, Play, 
  AlertCircle, CheckCircle, Flame, Compass, Sparkles,
  Cpu, Zap, Disc, RefreshCw as Gear
} from 'lucide-react';

interface HDD {
  hdd_uuid: string;
  display_name: string;
  last_mount_path: string;
  is_active: boolean;
  movie_count: number;
  scan_count: number;
  created_at?: string;
  last_seen_at?: string;
  visual_style?: string;
}

interface DashboardProps {
  onNavigateToLibrary: (hddUuid?: string) => void;
}

export default function Dashboard({ onNavigateToLibrary }: DashboardProps) {
  const [hdds, setHdds] = useState<HDD[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [showRegisterModal, setShowRegisterModal] = useState(false);
  const [isImportMode, setIsImportMode] = useState(false);
  
  // Registration Form State
  const [mountPath, setMountPath] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [registerError, setRegisterError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Rename State
  const [renameTarget, setRenameTarget] = useState<HDD | null>(null);
  const [newName, setNewName] = useState('');

  // Scanning State (polled from backend)
  const [scanStatus, setScanStatus] = useState<{
    is_scanning: boolean;
    current_hdd_uuid: string | null;
    summary: any | null;
    error: string | null;
  }>({
    is_scanning: false,
    current_hdd_uuid: null,
    summary: null,
    error: null
  });

  const fetchHDDs = async () => {
    try {
      const res = await fetch('http://127.0.0.1:5000/api/hdds');
      if (res.ok) {
        const data = await res.json();
        setHdds(data);
      }
    } catch (err) {
      console.error("Error fetching HDDs:", err);
    } finally {
      setIsLoading(false);
    }
  };

  const fetchScanStatus = async () => {
    try {
      const res = await fetch('http://127.0.0.1:5000/api/scan/status');
      if (res.ok) {
        const status = await res.json();
        setScanStatus(status);
        if (status.is_scanning) {
          setTimeout(fetchScanStatus, 1500);
        } else if (status.summary) {
          fetchHDDs();
        }
      }
    } catch (err) {
      console.error("Error fetching scan status:", err);
    }
  };

  useEffect(() => {
    fetchHDDs();
    fetchScanStatus();
  }, []);

  const handleRefreshDrives = async () => {
    setIsRefreshing(true);
    try {
      const res = await fetch('http://127.0.0.1:5000/api/hdds/refresh', { method: 'POST' });
      if (res.ok) {
        await fetchHDDs();
      }
    } catch (err) {
      console.error("Error refreshing drives:", err);
    } finally {
      setIsRefreshing(false);
    }
  };

  const handleUpdateStyle = async (uuid: string, style: string) => {
    try {
      const res = await fetch(`http://127.0.0.1:5000/api/hdds/${uuid}/style`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ visual_style: style })
      });
      if (res.ok) {
        fetchHDDs();
      }
    } catch (err) {
      console.error("Error updating HDD style:", err);
    }
  };

  const handleRegisterOrImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mountPath.trim()) {
      setRegisterError("Path is required.");
      return;
    }

    setIsSubmitting(true);
    setRegisterError('');

    const endpoint = isImportMode ? 'import' : 'register';
    const payload = isImportMode 
      ? { mount_path: mountPath }
      : { mount_path: mountPath, display_name: displayName || undefined };

    try {
      const res = await fetch(`http://127.0.0.1:5000/api/hdds/${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (res.ok) {
        setShowRegisterModal(false);
        setMountPath('');
        setDisplayName('');
        fetchHDDs();
      } else {
        setRegisterError(data.detail || "Action failed. Verify path exists.");
      }
    } catch (err) {
      setRegisterError("Connection error. Is API running?");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleRemoveHDD = async (uuid: string, name: string) => {
    if (!window.confirm(`Are you absolutely sure you want to remove HDD "${name}"?\n\nThis will remove registered library catalog items and history for this drive, but will NOT delete any physical files.`)) {
      return;
    }

    try {
      const res = await fetch(`http://127.0.0.1:5000/api/hdds/${uuid}`, { method: 'DELETE' });
      if (res.ok) {
        fetchHDDs();
      }
    } catch (err) {
      console.error("Error removing drive:", err);
    }
  };

  const handleRenameSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!renameTarget || !newName.trim()) return;

    try {
      const res = await fetch('http://127.0.0.1:5000/api/hdds/rename', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          hdd_uuid: renameTarget.hdd_uuid,
          display_name: newName,
          mount_path: renameTarget.last_mount_path,
          is_active: renameTarget.is_active ? 1 : 0
        })
      });
      if (res.ok) {
        setRenameTarget(null);
        setNewName('');
        fetchHDDs();
      }
    } catch (err) {
      console.error("Error renaming drive:", err);
    }
  };

  const triggerFolderScan = async (hdd: HDD) => {
    if (scanStatus.is_scanning) return;
    try {
      const res = await fetch('http://127.0.0.1:5000/api/scan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          hdd_uuid: hdd.hdd_uuid,
          mount_path: hdd.last_mount_path,
          scan_root: hdd.last_mount_path
        })
      });
      if (res.ok) {
        fetchScanStatus();
      }
    } catch (err) {
      console.error("Error triggering scan:", err);
    }
  };

  return (
    <div className="space-y-10 animate-fadeIn h-full overflow-y-auto pr-1 pb-24">
      {/* Dynamic Keyframes Injection */}
      <style>{`
        @keyframes cyber-scan {
          0% { transform: translateY(-100%); opacity: 0; }
          50% { opacity: 0.8; }
          100% { transform: translateY(100%); opacity: 0; }
        }
        @keyframes plasma-pulse {
          0%, 100% { filter: drop-shadow(0 0 5px #10b981) opacity(0.8); }
          50% { filter: drop-shadow(0 0 15px #39ff14) opacity(1); }
        }
        @keyframes gear-spin-cw {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }
        @keyframes gear-spin-ccw {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(-360deg); }
        }
        @keyframes crystalline-float {
          0%, 100% { transform: translateY(0px) rotate(0deg); }
          50% { transform: translateY(-6px) rotate(2deg); }
        }
        @keyframes active-neon-pulse {
          0%, 100% { box-shadow: 0 0 15px var(--glow-color, #06b6d4), inset 0 0 8px var(--glow-color, #06b6d4); }
          50% { box-shadow: 0 0 25px var(--glow-color-active, #d946ef), inset 0 0 15px var(--glow-color-active, #d946ef); }
        }
        .active-glow-frame {
          animation: active-neon-pulse 3s infinite ease-in-out;
        }
        .museum-shelf {
          position: relative;
          background: linear-gradient(180deg, #11111e 0%, #06060c 100%);
          border-bottom: 5px solid #1a1a2e;
          box-shadow: 0 12px 30px rgba(0,0,0,0.6);
        }
        .museum-shelf::after {
          content: '';
          position: absolute;
          bottom: -5px;
          left: 3%;
          width: 94%;
          height: 5px;
          background: #06b6d4;
          box-shadow: 0 0 15px #06b6d4;
          filter: blur(1.5px);
          opacity: 0.65;
        }
      `}</style>

      {/* Upper Panel Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 border-b border-cyber-border pb-6">
        <div>
          <h1 className="text-3xl font-extrabold text-cyber-header tracking-wide flex items-center gap-2">
            <span className="text-cyber-cyan text-glow-cyan">HDD</span> MUSEUM CABINET
          </h1>
          <p className="text-cyber-text text-sm mt-1">
            Displaying physical server hard disks as unique artifacts. Adjust their visual styles and connect drives to scan archives.
          </p>
        </div>
        
        <div className="flex items-center gap-3">
          <button 
            onClick={handleRefreshDrives}
            disabled={isRefreshing}
            className="flex items-center gap-2 px-4 py-2 bg-cyber-card border border-cyber-border hover:border-cyber-cyan hover:text-cyber-cyan hover:glow-cyan text-cyber-text text-sm font-semibold rounded-md transition-all duration-300 disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${isRefreshing ? 'animate-spin' : ''}`} />
            REFRESH DETECTED
          </button>
          
          <button 
            onClick={() => { setIsImportMode(false); setRegisterError(''); setShowRegisterModal(true); }}
            className="flex items-center gap-2 px-4 py-2 bg-cyber-card border border-cyber-border hover:border-cyber-magenta hover:text-cyber-magenta hover:glow-magenta text-cyber-text text-sm font-semibold rounded-md transition-all duration-300"
          >
            <Plus className="w-4 h-4" />
            REGISTER DRIVE
          </button>
        </div>
      </div>

      {/* Main Drive Grid Showcase */}
      {isLoading ? (
        <div className="flex flex-col items-center justify-center py-20 gap-4">
          <div className="w-12 h-12 border-4 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
          <p className="text-cyber-cyan text-sm tracking-widest font-mono">LOADING VAULT SYSTEMS...</p>
        </div>
      ) : hdds.length === 0 ? (
        <div className="border border-dashed border-cyber-border bg-cyber-card/30 rounded-xl p-12 text-center max-w-xl mx-auto space-y-4">
          <HardDrive className="w-16 h-16 text-cyber-text/50 mx-auto" />
          <h3 className="text-lg font-bold text-cyber-header">NO HDD CARTRIDGES MOUNTED</h3>
          <p className="text-cyber-text text-sm max-w-sm mx-auto">
            You haven't registered any hard drives to manage yet. Connect or register a local directory to begin building your media vault cabinet.
          </p>
          <div className="flex justify-center gap-3 pt-2">
            <button 
              onClick={() => { setIsImportMode(false); setRegisterError(''); setShowRegisterModal(true); }}
              className="px-5 py-2.5 bg-cyber-cyan hover:bg-cyber-cyan/80 text-black font-extrabold rounded-md shadow-lg shadow-cyber-cyan/20 transition-all text-sm"
            >
              Register New HDD
            </button>
            <button 
              onClick={() => { setIsImportMode(true); setRegisterError(''); setShowRegisterModal(true); }}
              className="px-5 py-2.5 bg-cyber-card border border-cyber-border hover:border-cyber-magenta text-cyber-text font-bold rounded-md transition-all text-sm"
            >
              Import Existing HDD
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-16">
          {/* Visual Shelf Row representing a display case */}
          <div className="museum-shelf rounded-2xl p-8 pb-10 border border-cyber-border/40">
            <div className="absolute top-3 left-4 flex items-center gap-2 text-xs font-mono text-cyber-cyan/60">
              <Compass className="w-4 h-4 animate-spin-slow" />
              <span>ARTIFACT SHELF A // MOUNTED CORES</span>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 mt-4">
              {hdds.map((hdd) => {
                const isScanningThis = scanStatus.is_scanning && scanStatus.current_hdd_uuid === hdd.hdd_uuid;
                const style = hdd.visual_style || 'cyberpunk';
                
                // Styling configurations
                let cardClass = "";
                let glowColor = "";
                let glowColorActive = "";
                let styleHeader = "";
                let styleBg = "";
                let customGraphic = null;

                if (style === 'nuclear') {
                  glowColor = "#10b981";
                  glowColorActive = "#39ff14";
                  cardClass = "border-emerald-500/30 bg-gradient-to-br from-[#0c1f17] to-[#040906]";
                  styleHeader = "text-emerald-400";
                  styleBg = "bg-emerald-950/40 border-emerald-900/60";
                  customGraphic = (
                    <div className="absolute inset-0 pointer-events-none overflow-hidden opacity-30 flex items-center justify-center">
                      {/* Hazardous core container */}
                      <div className="w-28 h-28 border border-emerald-500/20 rounded-full flex items-center justify-center animate-pulse">
                        <div className="w-20 h-20 border border-dashed border-emerald-500/30 rounded-full flex items-center justify-center">
                          <Flame className="w-10 h-10 text-emerald-500 animate-bounce" style={{ animationDuration: '3s' }} />
                        </div>
                      </div>
                      <div className="absolute top-2 left-2 text-[9px] font-mono text-emerald-500 tracking-tighter">
                        REACTOR INTRINSIC: ACTIVE
                      </div>
                      <div className="absolute bottom-2 right-2 text-[9px] font-mono text-emerald-500 tracking-tighter">
                        HAZARD STAGE 3
                      </div>
                    </div>
                  );
                } else if (style === 'steampunk') {
                  glowColor = "#d97706";
                  glowColorActive = "#f59e0b";
                  cardClass = "border-amber-700/40 bg-gradient-to-br from-[#241710] to-[#0e0a07]";
                  styleHeader = "text-amber-500";
                  styleBg = "bg-amber-950/30 border-amber-900/40";
                  customGraphic = (
                    <div className="absolute inset-0 pointer-events-none overflow-hidden opacity-30">
                      {/* Rotating mechanical gears */}
                      <div className="absolute -top-6 -right-6">
                        <Gear className="w-20 h-20 text-amber-700" style={{ animation: 'gear-spin-cw 20s infinite linear' }} />
                      </div>
                      <div className="absolute -bottom-8 -left-8">
                        <Gear className="w-24 h-24 text-amber-800" style={{ animation: 'gear-spin-ccw 25s infinite linear' }} />
                      </div>
                      <div className="absolute top-3 left-3 text-[9px] font-mono text-amber-600">
                        PRESSURE DIAL: 85%
                      </div>
                    </div>
                  );
                } else if (style === 'aether') {
                  glowColor = "#8b5cf6";
                  glowColorActive = "#a78bfa";
                  cardClass = "border-violet-500/30 bg-gradient-to-br from-[#161226] to-[#07050f]";
                  styleHeader = "text-violet-400";
                  styleBg = "bg-violet-950/30 border-violet-900/40";
                  customGraphic = (
                    <div className="absolute inset-0 pointer-events-none overflow-hidden opacity-40">
                      {/* Starry crystal shards floating */}
                      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2" style={{ animation: 'crystalline-float 4s infinite ease-in-out' }}>
                        <Sparkles className="w-12 h-12 text-violet-400 animate-pulse" />
                      </div>
                      <div className="absolute top-3 right-3 text-[9px] font-mono text-violet-400 flex items-center gap-1">
                        <Sparkles className="w-2.5 h-2.5 text-violet-400" /> AETHER CORE
                      </div>
                    </div>
                  );
                } else {
                  // Default standard Cyberpunk style
                  glowColor = "#06b6d4";
                  glowColorActive = "#d946ef";
                  cardClass = "border-cyber-cyan/30 bg-gradient-to-br from-[#0c1824] to-[#05090f]";
                  styleHeader = "text-cyber-cyan";
                  styleBg = "bg-cyber-bg/60 border-cyber-border";
                  customGraphic = (
                    <div className="absolute inset-0 pointer-events-none overflow-hidden">
                      {/* Matrix CRT scan lines */}
                      <div className="absolute top-0 left-0 w-full h-[2px] bg-gradient-to-r from-transparent via-cyber-cyan to-transparent opacity-40" style={{ animation: 'cyber-scan 3s infinite linear' }} />
                      <div className="absolute bottom-2 left-2 text-[9px] font-mono text-cyber-cyan/50 uppercase">
                        SYS: NEON_CYBER_LINKED
                      </div>
                    </div>
                  );
                }

                return (
                  <div 
                    key={hdd.hdd_uuid}
                    className={`relative group border rounded-2xl overflow-hidden transition-all duration-500 flex flex-col ${cardClass} ${
                      hdd.is_active 
                        ? 'active-glow-frame' 
                        : 'opacity-50 hover:opacity-100'
                    }`}
                    style={{
                      '--glow-color': glowColor,
                      '--glow-color-active': glowColorActive
                    } as React.CSSProperties}
                  >
                    {/* Visual Cartridge Notch Design */}
                    <div className="absolute top-0 right-0 w-16 h-8 bg-black/60 border-b border-l border-cyber-border/40 rounded-bl-2xl flex items-center justify-center font-mono text-[9px] text-cyber-text/50 tracking-wider">
                      CART_{style.substring(0, 3).toUpperCase()}
                    </div>

                    {/* Themed Graphic Overlay */}
                    {customGraphic}

                    {/* Main Body */}
                    <div className="p-6 space-y-4 flex-1 z-10">
                      {/* Title and Style Select Dropdown */}
                      <div className="flex items-start gap-4">
                        <div className={`p-3 rounded-xl border transition-colors ${
                          hdd.is_active 
                            ? 'bg-black/40 border-cyber-cyan/30 text-cyber-cyan' 
                            : 'bg-black/60 border-cyber-border text-cyber-text'
                        }`}>
                          <HardDrive className={`w-8 h-8 ${hdd.is_active && !isScanningThis ? 'animate-pulse' : ''} ${isScanningThis ? 'animate-bounce' : ''}`} />
                        </div>
                        
                        <div className="space-y-1 pr-12 flex-1">
                          <h3 className={`font-bold text-lg group-hover:text-cyber-header transition-colors truncate ${styleHeader}`}>
                            {hdd.display_name}
                          </h3>
                          
                          <div className="flex items-center gap-2">
                            <span className={`w-2 h-2 rounded-full ${hdd.is_active ? 'bg-cyber-green animate-ping' : 'bg-red-500'}`}></span>
                            <span className="font-mono text-[9px] tracking-wider uppercase font-extrabold">
                              {hdd.is_active ? 'ONLINE' : 'DISCONNECTED'}
                            </span>
                          </div>
                        </div>
                      </div>

                      {/* Info Table */}
                      <div className={`p-4 rounded-xl font-mono text-[11px] space-y-2 border ${styleBg}`}>
                        <div className="flex justify-between items-center gap-2">
                          <span className="text-cyber-text/50">MOUNT PATH:</span>
                          <span className="text-cyber-header truncate max-w-[150px]" title={hdd.last_mount_path}>
                            {hdd.last_mount_path}
                          </span>
                        </div>
                        <div className="flex justify-between items-center">
                          <span className="text-cyber-text/50">SERIAL ID:</span>
                          <span className="text-cyber-text" title={hdd.hdd_uuid}>
                            {hdd.hdd_uuid.substring(0, 8)}...
                          </span>
                        </div>
                        <div className="flex justify-between items-center border-t border-cyber-border/40 pt-2 mt-1">
                          <span className="text-cyber-text/50">VAULT MOVIES:</span>
                          <span className="font-extrabold text-cyber-header">{hdd.movie_count} items</span>
                        </div>
                      </div>

                      {/* Theme Style Selection Controls */}
                      <div className="space-y-1">
                        <label className="block text-[8px] font-mono font-bold tracking-widest text-cyber-text/60 uppercase">
                          Visual Artifact Style Archetype
                        </label>
                        <div className="grid grid-cols-4 gap-1">
                          {[
                            { key: 'cyberpunk', label: 'Cyber', icon: Cpu },
                            { key: 'nuclear', label: 'Nuke', icon: Zap },
                            { key: 'steampunk', label: 'Steam', icon: Disc },
                            { key: 'aether', label: 'Aether', icon: Sparkles }
                          ].map((opt) => {
                            const IconComponent = opt.icon;
                            return (
                              <button
                                key={opt.key}
                                type="button"
                                onClick={() => handleUpdateStyle(hdd.hdd_uuid, opt.key)}
                                className={`py-1 px-1 flex flex-col items-center justify-center gap-0.5 rounded text-[9px] font-mono border transition-all ${
                                  style === opt.key 
                                    ? 'bg-cyber-cyan/15 border-cyber-cyan text-cyber-cyan font-bold' 
                                    : 'bg-black/30 border-cyber-border text-cyber-text hover:border-cyber-text/30 hover:text-cyber-header'
                                }`}
                              >
                                <IconComponent className="w-3 h-3" />
                                <span>{opt.label}</span>
                              </button>
                            );
                          })}
                        </div>
                      </div>

                      {/* Scan Progress Bar (if active scan) */}
                      {isScanningThis && (
                        <div className="space-y-1.5 p-2.5 bg-cyber-cyan/5 border border-cyber-cyan/20 rounded-xl">
                          <div className="flex justify-between items-center text-[10px] font-mono text-cyber-cyan font-semibold">
                            <span className="animate-pulse">PARSING DISK DIRECTORY...</span>
                            <span>WAIT</span>
                          </div>
                          <div className="h-1.5 bg-black/60 rounded-full overflow-hidden border border-cyber-cyan/20">
                            <div className="h-full bg-cyber-cyan animate-pulse rounded-full" style={{ width: '100%' }}></div>
                          </div>
                        </div>
                      )}

                      {/* Scanning Summary from last finished scan */}
                      {scanStatus.summary && scanStatus.current_hdd_uuid === hdd.hdd_uuid && !scanStatus.is_scanning && (
                        <div className="p-2.5 bg-cyber-green/5 border border-cyber-green/20 rounded-xl text-[10px] font-mono text-cyber-green space-y-1">
                          <div className="flex items-center gap-1 font-bold">
                            <CheckCircle className="w-3.5 h-3.5" />
                            <span>SCAN COMPLETE</span>
                          </div>
                          <div className="grid grid-cols-2 gap-1 text-[9px] text-cyber-text">
                            <span>FOUND: {scanStatus.summary.added_count} new</span>
                            <span>MISSING: {scanStatus.summary.marked_missing_count}</span>
                          </div>
                        </div>
                      )}

                      {scanStatus.error && scanStatus.current_hdd_uuid === hdd.hdd_uuid && !scanStatus.is_scanning && (
                        <div className="p-2.5 bg-red-950/20 border border-red-500/20 rounded-xl text-[10px] font-mono text-red-400 flex items-start gap-1.5">
                          <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                          <span>{scanStatus.error}</span>
                        </div>
                      )}
                    </div>

                    {/* Action Footer Button Tray */}
                    <div className="bg-black/40 px-6 py-3 border-t border-cyber-border/40 flex items-center justify-between gap-2 z-10">
                      <div className="flex items-center gap-1">
                        <button 
                          onClick={() => { setRenameTarget(hdd); setNewName(hdd.display_name); }}
                          className="p-1.5 text-cyber-text hover:text-cyber-cyan hover:bg-cyber-cyan/10 rounded transition-all"
                          title="Rename Drive"
                        >
                          <Edit2 className="w-4 h-4" />
                        </button>
                        <button 
                          onClick={() => handleRemoveHDD(hdd.hdd_uuid, hdd.display_name)}
                          className="p-1.5 text-cyber-text hover:text-red-400 hover:bg-red-400/10 rounded transition-all"
                          title="Remove From Vault"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>

                      <div className="flex items-center gap-2">
                        {!!hdd.is_active && (
                          <button 
                            onClick={() => triggerFolderScan(hdd)}
                            disabled={scanStatus.is_scanning}
                            className="flex items-center gap-1.5 px-3 py-1 bg-cyber-cyan/10 hover:bg-cyber-cyan/20 border border-cyber-cyan/30 text-cyber-cyan text-xs font-bold rounded-lg transition-all disabled:opacity-50"
                          >
                            <Play className="w-3 h-3 fill-cyber-cyan" />
                            SCAN
                          </button>
                        )}
                        
                        <button 
                          onClick={() => onNavigateToLibrary(hdd.hdd_uuid)}
                          className="flex items-center gap-1 px-3 py-1 bg-cyber-border hover:bg-cyber-border/80 border border-cyber-border hover:border-cyber-text/30 text-cyber-header text-xs font-bold rounded-lg transition-all"
                        >
                          EXPLORE
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* Register/Import Drive Modal Dialog */}
      {showRegisterModal && (
        <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 animate-fadeIn">
          <div className="bg-cyber-card border border-cyber-cyan/30 rounded-2xl max-w-md w-full overflow-hidden shadow-2xl shadow-cyber-cyan/10 animate-scaleUp">
            {/* Modal Header */}
            <div className="bg-cyber-card-hover px-6 py-4 border-b border-cyber-border flex items-center justify-between">
              <h3 className="font-extrabold text-cyber-header tracking-wide flex items-center gap-2 uppercase">
                <span className="text-cyber-cyan text-glow-cyan">{isImportMode ? 'Import' : 'Register'}</span> HDD Cartridge
              </h3>
              <button 
                onClick={() => setShowRegisterModal(false)}
                className="text-cyber-text hover:text-cyber-header transition-colors text-lg font-bold"
              >
                &times;
              </button>
            </div>

            {/* Toggle tabs inside modal */}
            <div className="flex border-b border-cyber-border bg-cyber-bg/50">
              <button
                type="button"
                onClick={() => { setIsImportMode(false); setRegisterError(''); }}
                className={`flex-1 py-3 text-xs font-bold tracking-wider uppercase border-b-2 transition-all ${
                  !isImportMode 
                    ? 'border-cyber-cyan text-cyber-cyan bg-cyber-card-hover/20' 
                    : 'border-transparent text-cyber-text hover:text-cyber-header'
                }`}
              >
                Register New Drive
              </button>
              <button
                type="button"
                onClick={() => { setIsImportMode(true); setRegisterError(''); }}
                className={`flex-1 py-3 text-xs font-bold tracking-wider uppercase border-b-2 transition-all ${
                  isImportMode 
                    ? 'border-cyber-magenta text-cyber-magenta bg-cyber-card-hover/20' 
                    : 'border-transparent text-cyber-text hover:text-cyber-header'
                }`}
              >
                Import Existing Drive
              </button>
            </div>

            {/* Modal Form */}
            <form onSubmit={handleRegisterOrImport} className="p-6 space-y-4">
              <div className="space-y-1">
                <label className="block text-[11px] font-mono font-bold tracking-widest text-cyber-text uppercase">
                  Local Directory Folder Path
                </label>
                <input 
                  type="text" 
                  value={mountPath}
                  onChange={(e) => setMountPath(e.target.value)}
                  placeholder="e.g. D:\Media\Movies"
                  className="w-full bg-cyber-bg/80 border border-cyber-border focus:border-cyber-cyan rounded-lg px-3 py-2 text-sm text-cyber-header font-mono outline-none transition-colors"
                  required
                />
                <p className="text-[10px] text-cyber-text/60 font-mono">
                  {isImportMode 
                    ? "Locate a folder that already contains an .identity file from a past installation."
                    : "Creates a unique .identity.json metadata file inside the designated folder root."}
                </p>
              </div>

              {!isImportMode && (
                <div className="space-y-1">
                  <label className="block text-[11px] font-mono font-bold tracking-widest text-cyber-text uppercase">
                    Cabinet Display Name (Optional)
                  </label>
                  <input 
                    type="text" 
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                    placeholder="e.g. My Anime Disk"
                    className="w-full bg-cyber-bg/80 border border-cyber-border focus:border-cyber-cyan rounded-lg px-3 py-2 text-sm text-cyber-header outline-none transition-colors"
                  />
                </div>
              )}

              {registerError && (
                <div className="p-3 bg-red-950/20 border border-red-500/20 text-red-400 text-xs font-mono rounded flex items-start gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{registerError}</span>
                </div>
              )}

              {/* Action Buttons */}
              <div className="flex items-center justify-end gap-3 pt-2">
                <button 
                  type="button"
                  onClick={() => setShowRegisterModal(false)}
                  className="px-4 py-2 border border-cyber-border hover:border-cyber-text/30 text-cyber-text text-sm rounded-lg transition-all"
                >
                  Cancel
                </button>
                <button 
                  type="submit"
                  disabled={isSubmitting}
                  className={`px-5 py-2 font-extrabold text-black text-sm rounded-lg transition-all shadow-lg ${
                    isImportMode 
                      ? 'bg-cyber-magenta hover:bg-cyber-magenta/80 shadow-cyber-magenta/25' 
                      : 'bg-cyber-cyan hover:bg-cyber-cyan/80 shadow-cyber-cyan/20'
                  } disabled:opacity-50`}
                >
                  {isSubmitting ? "Processing..." : isImportMode ? "Import Drive" : "Register Drive"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Rename Dialog Modal */}
      {renameTarget && (
        <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 animate-fadeIn">
          <div className="bg-cyber-card border border-cyber-cyan/30 rounded-2xl max-w-sm w-full overflow-hidden shadow-2xl animate-scaleUp">
            <div className="bg-cyber-card-hover px-6 py-4 border-b border-cyber-border flex items-center justify-between">
              <h3 className="font-extrabold text-cyber-header tracking-wide uppercase text-sm">
                Rename HDD Display Name
              </h3>
              <button onClick={() => setRenameTarget(null)} className="text-cyber-text hover:text-cyber-header text-lg font-bold">
                &times;
              </button>
            </div>
            <form onSubmit={handleRenameSubmit} className="p-6 space-y-4">
              <div className="space-y-1">
                <label className="block text-[10px] font-mono font-bold tracking-widest text-cyber-text uppercase">
                  New Display Label
                </label>
                <input 
                  type="text" 
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className="w-full bg-cyber-bg/80 border border-cyber-border focus:border-cyber-cyan rounded-lg px-3 py-2 text-sm text-cyber-header outline-none transition-colors"
                  required
                />
              </div>
              <div className="flex items-center justify-end gap-2 pt-2">
                <button 
                  type="button"
                  onClick={() => setRenameTarget(null)}
                  className="px-4 py-2 border border-cyber-border text-cyber-text text-sm rounded-lg transition-all"
                >
                  Cancel
                </button>
                <button 
                  type="submit"
                  className="px-5 py-2 bg-cyber-cyan hover:bg-cyber-cyan/85 text-black font-extrabold text-sm rounded-lg transition-all"
                >
                  Save Label
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
