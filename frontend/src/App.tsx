import { useState } from 'react';
import Sidebar from './components/Sidebar';
import Dashboard from './components/Dashboard';
import Library from './components/Library';
import RandomPicker from './components/RandomPicker';
import Maintenance from './components/Maintenance';

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [selectedHddUuid, setSelectedHddUuid] = useState<string | undefined>(undefined);

  const handleNavigateToLibrary = (hddUuid?: string) => {
    setSelectedHddUuid(hddUuid);
    setActiveTab('library');
  };

  const renderContent = () => {
    switch (activeTab) {
      case 'dashboard':
        return <Dashboard onNavigateToLibrary={handleNavigateToLibrary} />;
      case 'library':
        return <Library initialHddUuid={selectedHddUuid} />;
      case 'random':
        return <RandomPicker />;
      case 'maintenance':
        return <Maintenance />;
      default:
        return <Dashboard onNavigateToLibrary={handleNavigateToLibrary} />;
    }
  };

  return (
    <div className="flex flex-col h-screen max-h-screen overflow-hidden bg-cyber-bg text-cyber-text antialiased">
      {/* Glow highlight strip at top */}
      <div className="fixed top-0 left-0 right-0 h-0.5 bg-gradient-to-r from-cyber-cyan via-cyber-magenta to-cyber-yellow z-50"></div>

      {/* Floating Bottom Navigator */}
      <Sidebar 
        activeTab={activeTab} 
        onTabChange={(tab) => { 
          // Reset Selected HDD when manually clicking the library tab
          if (tab !== 'library') {
            setSelectedHddUuid(undefined);
          }
          setActiveTab(tab); 
        }} 
      />

      {/* Main Content Area */}
      <main className="flex-1 overflow-hidden w-full flex flex-col">
        {/* Dynamic page contents */}
        <div className="relative flex-1 flex flex-col overflow-hidden">
          {renderContent()}
        </div>
      </main>
    </div>
  );
}
