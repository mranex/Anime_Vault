import { useState, useEffect } from 'react';
import type { FormEvent } from 'react';
import { 
  Database, Download, Upload, FolderOpen, ShieldCheck, 
  AlertTriangle, BarChart2, CheckCircle2 
} from 'lucide-react';

interface SystemInfo {
  database_path: string;
  database_size_bytes: number;
  backups_dir: string;
  data_dir: string;
  identity_filename: string;
}

export default function Maintenance() {
  const [sysInfo, setSysInfo] = useState<SystemInfo | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [actionMessage, setActionMessage] = useState<{
    text: string;
    type: 'success' | 'error';
  } | null>(null);

  // Form inputs for maintenance
  const [backupPath, setBackupPath] = useState('');
  const [exportPath, setExportPath] = useState('');
  const [importPath, setImportPath] = useState('');
  
  const [isSubmitting, setIsSubmitting] = useState(false);

  const fetchSystemInfo = async () => {
    try {
      const res = await fetch('http://127.0.0.1:5000/api/system/info');
      if (res.ok) {
        const data = await res.json();
        setSysInfo(data);
        
        // Populate suggested paths using standard timestamp tags
        const dateSlug = new Date().toISOString().replace(/T/, '_').replace(/:/g, '').split('.')[0];
        setBackupPath(`${data.backups_dir}\\movie_vault_backup_${dateSlug}.db`);
        setExportPath(`${data.data_dir}\\movie_vault_export_${dateSlug}.json`);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchSystemInfo();
  }, []);

  const handleOpenFolder = async () => {
    try {
      await fetch('http://127.0.0.1:5000/api/system/open-data-folder', { method: 'POST' });
    } catch (err) {
      console.error(err);
    }
  };

  const triggerBackup = async (e: FormEvent) => {
    e.preventDefault();
    if (!backupPath.trim()) return;

    setIsSubmitting(true);
    setActionMessage(null);
    try {
      const res = await fetch('http://127.0.0.1:5000/api/maintenance/backup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ destination_path: backupPath })
      });
      const data = await res.json();
      if (res.ok) {
        setActionMessage({
          text: `Database backup created successfully: ${data.destination_path} (${(data.size_bytes / 1024).toFixed(1)} KB)`,
          type: 'success'
        });
        fetchSystemInfo();
      } else {
        setActionMessage({ text: data.detail || "Backup failed.", type: 'error' });
      }
    } catch (err) {
      setActionMessage({ text: "Connection error.", type: 'error' });
    } finally {
      setIsSubmitting(false);
    }
  };

  const triggerExport = async (e: FormEvent) => {
    e.preventDefault();
    if (!exportPath.trim()) return;

    setIsSubmitting(true);
    setActionMessage(null);
    try {
      const res = await fetch('http://127.0.0.1:5000/api/maintenance/export', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ destination_path: exportPath })
      });
      const data = await res.json();
      if (res.ok) {
        setActionMessage({
          text: `Library exported to JSON successfully: ${data.destination_path}`,
          type: 'success'
        });
      } else {
        setActionMessage({ text: data.detail || "Export failed.", type: 'error' });
      }
    } catch (err) {
      setActionMessage({ text: "Connection error.", type: 'error' });
    } finally {
      setIsSubmitting(false);
    }
  };

  const triggerImport = async (e: FormEvent) => {
    e.preventDefault();
    if (!importPath.trim()) return;

    if (!window.confirm("Importing a library export will merge external items into your SQLite database. Existing entries will be kept, and an automatic backup of your current database will be created first. Proceed?")) {
      return;
    }

    setIsSubmitting(true);
    setActionMessage(null);
    try {
      const res = await fetch('http://127.0.0.1:5000/api/maintenance/import', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source_path: importPath })
      });
      const data = await res.json();
      if (res.ok) {
        setActionMessage({
          text: `JSON Library merged successfully! Backed up old database first to: ${data.backup_created}`,
          type: 'success'
        });
        setImportPath('');
        fetchSystemInfo();
      } else {
        setActionMessage({ text: data.detail || "Import failed. Verify JSON structure is correct.", type: 'error' });
      }
    } catch (err) {
      setActionMessage({ text: "Connection error.", type: 'error' });
    } finally {
      setIsSubmitting(false);
    }
  };

  const formatSize = (bytes: number) => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  return (
    <div className="space-y-8 animate-fadeIn h-full overflow-y-auto pr-1 pb-24">
      {/* Header Panel */}
      <div className="border-b border-cyber-border pb-4">
        <h1 className="text-3xl font-extrabold text-cyber-header tracking-wide flex items-center gap-2">
          <span className="text-cyber-cyan text-glow-cyan">SYSTEM</span> MAINTENANCE
        </h1>
        <p className="text-cyber-text text-sm mt-1">
          Perform administrative functions, create standalone local SQLite backups, and sync library items across servers via UTF-8 JSON.
        </p>
      </div>

      {/* Global alert feedback banners */}
      {actionMessage && (
        <div className={`p-4 border rounded-lg flex items-start gap-3 font-mono text-xs ${
          actionMessage.type === 'success' 
            ? 'bg-cyber-green/10 border-cyber-green/30 text-cyber-green text-glow-green' 
            : 'bg-red-950/20 border-red-500/20 text-red-400'
        }`}>
          {actionMessage.type === 'success' ? (
            <CheckCircle2 className="w-5 h-5 shrink-0 mt-0.5" />
          ) : (
            <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" />
          )}
          <span>{actionMessage.text}</span>
        </div>
      )}

      {isLoading ? (
        <div className="flex flex-col items-center py-20 gap-4">
          <div className="w-10 h-10 border-4 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
          <p className="text-cyber-cyan text-xs font-mono">LOADING STATS...</p>
        </div>
      ) : sysInfo && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          
          {/* Left Columns: Operations Cards */}
          <div className="lg:col-span-2 space-y-6">
            
            {/* Database Backup Card */}
            <div className="bg-cyber-card border border-cyber-border rounded-xl p-6 space-y-4">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-cyber-cyan/10 border border-cyber-cyan/30 text-cyber-cyan rounded-lg">
                  <Database className="w-6 h-6" />
                </div>
                <div>
                  <h3 className="font-extrabold text-cyber-header text-sm tracking-wide">SQLITE DATABASE BACKUP</h3>
                  <p className="text-cyber-text text-xs">Create a raw backup binary of your local database.</p>
                </div>
              </div>
              
              <form onSubmit={triggerBackup} className="space-y-3 pt-2">
                <div className="space-y-1">
                  <label className="block text-[10px] font-mono font-bold tracking-widest text-cyber-text/50 uppercase">
                    Destination File Path
                  </label>
                  <input 
                    type="text"
                    value={backupPath}
                    onChange={(e) => setBackupPath(e.target.value)}
                    className="w-full bg-cyber-bg border border-cyber-border focus:border-cyber-cyan rounded px-3 py-2 text-xs font-mono text-cyber-header outline-none"
                    required
                  />
                </div>
                
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-5 py-2 bg-cyber-cyan hover:bg-cyber-cyan/85 text-black font-extrabold text-xs rounded transition-all shadow-md shadow-cyber-cyan/10 uppercase"
                >
                  Backup Database
                </button>
              </form>
            </div>

            {/* Export JSON Card */}
            <div className="bg-cyber-card border border-cyber-border rounded-xl p-6 space-y-4">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-cyber-magenta/10 border border-cyber-magenta/30 text-cyber-magenta rounded-lg">
                  <Download className="w-6 h-6" />
                </div>
                <div>
                  <h3 className="font-extrabold text-cyber-header text-sm tracking-wide">EXPORT LIBRARY TO JSON</h3>
                  <p className="text-cyber-text text-xs">Compile and download all hard disks, library items, tags and scan histories to a standard JSON file.</p>
                </div>
              </div>
              
              <form onSubmit={triggerExport} className="space-y-3 pt-2">
                <div className="space-y-1">
                  <label className="block text-[10px] font-mono font-bold tracking-widest text-cyber-text/50 uppercase">
                    Export Output Path
                  </label>
                  <input 
                    type="text"
                    value={exportPath}
                    onChange={(e) => setExportPath(e.target.value)}
                    className="w-full bg-cyber-bg border border-cyber-border focus:border-cyber-cyan rounded px-3 py-2 text-xs font-mono text-cyber-header outline-none"
                    required
                  />
                </div>
                
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-5 py-2 bg-cyber-magenta hover:bg-cyber-magenta/85 text-white font-extrabold text-xs rounded transition-all shadow-md shadow-cyber-magenta/15 uppercase"
                >
                  Export Catalog
                </button>
              </form>
            </div>

            {/* Import JSON Card */}
            <div className="bg-cyber-card border border-cyber-border rounded-xl p-6 space-y-4">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-cyber-yellow/10 border border-cyber-yellow/30 text-cyber-yellow rounded-lg">
                  <Upload className="w-6 h-6" />
                </div>
                <div>
                  <h3 className="font-extrabold text-cyber-header text-sm tracking-wide">IMPORT & MERGE JSON CATALOG</h3>
                  <p className="text-cyber-text text-xs">Import a previously exported JSON library file. Merges new records without deleting existing items.</p>
                </div>
              </div>
              
              <form onSubmit={triggerImport} className="space-y-3 pt-2">
                <div className="space-y-1">
                  <label className="block text-[10px] font-mono font-bold tracking-widest text-cyber-text/50 uppercase">
                    Source JSON file path
                  </label>
                  <input 
                    type="text"
                    value={importPath}
                    onChange={(e) => setImportPath(e.target.value)}
                    placeholder="e.g. C:\backups\my_export.json"
                    className="w-full bg-cyber-bg border border-cyber-border focus:border-cyber-cyan rounded px-3 py-2 text-xs font-mono text-cyber-header outline-none"
                    required
                  />
                </div>
                
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-5 py-2 bg-cyber-yellow hover:bg-cyber-yellow/85 text-black font-extrabold text-xs rounded transition-all shadow-md shadow-cyber-yellow/15 uppercase"
                >
                  Merge Import Catalog
                </button>
              </form>
            </div>
          </div>

          {/* Right Columns: Data location details & Warning panels */}
          <div className="space-y-6">
            {/* System Info card */}
            <div className="bg-cyber-card border border-cyber-border rounded-xl p-5 space-y-4">
              <h3 className="font-extrabold text-cyber-header border-b border-cyber-border pb-2 flex items-center gap-2 text-xs uppercase">
                <BarChart2 className="w-4 h-4 text-cyber-cyan" />
                ACTIVE METRICS
              </h3>

              <div className="space-y-3 font-mono text-[11px]">
                <div className="space-y-0.5">
                  <span className="text-cyber-text/50 block">SQLITE DB SIZE</span>
                  <span className="text-cyber-cyan font-bold block">{formatSize(sysInfo.database_size_bytes)}</span>
                </div>
                <div className="space-y-0.5">
                  <span className="text-cyber-text/50 block">METADATA FILENAME</span>
                  <span className="text-cyber-header block">{sysInfo.identity_filename}</span>
                </div>
                <div className="space-y-0.5 border-t border-cyber-border/40 pt-2">
                  <span className="text-cyber-text/50 block">DATABASE LOCATION</span>
                  <span className="text-cyber-text break-all block" title={sysInfo.database_path}>{sysInfo.database_path}</span>
                </div>
              </div>

              <button
                onClick={handleOpenFolder}
                className="w-full flex items-center justify-center gap-2 py-2 bg-cyber-bg border border-cyber-border hover:border-cyber-cyan text-cyber-text hover:text-cyber-cyan text-xs font-bold font-mono rounded-lg transition-all"
              >
                <FolderOpen className="w-3.5 h-3.5" />
                OPEN DATA DIRECTORY
              </button>
            </div>

            {/* Shield Check Note */}
            <div className="bg-cyber-card border border-cyber-border rounded-xl p-5 space-y-3">
              <h3 className="font-extrabold text-cyber-header flex items-center gap-2 text-xs uppercase">
                <ShieldCheck className="w-4 h-4 text-cyber-green" />
                RESTORE GUARANTEES
              </h3>
              <p className="text-[10px] text-cyber-text leading-relaxed">
                App database operations only affect movie indexes and tagging statistics inside SQLite. Custom folder mounts on connected hard disks are never modified, overwritten, or cleared by the vault manager.
              </p>
            </div>
          </div>
          
        </div>
      )}
    </div>
  );
}
