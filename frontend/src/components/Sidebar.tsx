import { useState } from 'react';
import { HardDrive, Film, Dices, Sliders } from 'lucide-react';

interface SidebarProps {
  activeTab: string;
  onTabChange: (tab: string) => void;
}

export default function Sidebar({ activeTab, onTabChange }: SidebarProps) {
  const [hoveredTab, setHoveredTab] = useState<string | null>(null);

  const menuItems = [
    { 
      id: 'dashboard', 
      label: 'HDD CABINET', 
      icon: HardDrive, 
      colorClass: 'text-cyber-cyan',
      glowColor: 'shadow-[0_0_15px_#06b6d4]'
    },
    { 
      id: 'library', 
      label: 'MOVIE VAULT', 
      icon: Film, 
      colorClass: 'text-cyber-cyan',
      glowColor: 'shadow-[0_0_15px_#06b6d4]'
    },
    { 
      id: 'random', 
      label: 'ANIME DECRYPTER', 
      icon: Dices, 
      colorClass: 'text-cyber-magenta',
      glowColor: 'shadow-[0_0_15px_#d946ef]'
    },
    { 
      id: 'maintenance', 
      label: 'MAINTENANCE', 
      icon: Sliders, 
      colorClass: 'text-cyber-cyan',
      glowColor: 'shadow-[0_0_15px_#06b6d4]'
    }
  ];

  return (
    <div className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50">
      <nav className="flex items-center justify-center bg-black/70 backdrop-blur-xl border border-cyber-border/80 px-8 py-3.5 rounded-full shadow-[0_15px_50px_rgba(0,0,0,0.9)] gap-6 sm:gap-8 border-b-2 border-b-cyber-border">
        {menuItems.map((item) => {
          const IconComponent = item.icon;
          const isActive = activeTab === item.id;
          const isHovered = hoveredTab === item.id;
          
          return (
            <div 
              key={item.id} 
              className="relative flex flex-col items-center"
              onMouseEnter={() => setHoveredTab(item.id)}
              onMouseLeave={() => setHoveredTab(null)}
            >
              {/* Floating HUD Tooltip */}
              <div 
                className={`absolute -top-12 bg-black/95 border border-cyber-border text-[9px] sm:text-[10px] font-mono tracking-widest px-3 py-1 rounded-md shadow-2xl transition-all duration-300 transform pointer-events-none whitespace-nowrap ${
                  isHovered 
                    ? 'opacity-100 translate-y-0 scale-100' 
                    : 'opacity-0 translate-y-2 scale-95'
                } ${item.id === 'random' ? 'text-cyber-magenta' : 'text-cyber-cyan'}`}
              >
                [ {item.label} ]
              </div>

              {/* Icon Interactive Button */}
              <button
                onClick={() => onTabChange(item.id)}
                className={`p-3 rounded-full border transition-all duration-300 ease-out transform hover:scale-130 hover:-translate-y-2 cursor-pointer ${
                  isActive 
                    ? item.id === 'random'
                      ? 'bg-cyber-magenta/15 border-cyber-magenta text-cyber-magenta shadow-[0_0_15px_rgba(217,70,239,0.25)]'
                      : 'bg-cyber-cyan/15 border-cyber-cyan text-cyber-cyan shadow-[0_0_15px_rgba(6,182,212,0.25)]'
                    : 'bg-cyber-card/30 border-cyber-border/40 text-cyber-text hover:text-cyber-header hover:border-cyber-border'
                }`}
              >
                <IconComponent className="w-5 h-5 sm:w-6 sm:h-6" />
              </button>

              {/* Status Glowing Capsule Light Underneath */}
              <div 
                className={`h-1 rounded-full mt-2 transition-all duration-300 ${
                  isActive 
                    ? item.id === 'random'
                      ? 'w-6 bg-cyber-magenta shadow-[0_0_8px_#d946ef]'
                      : 'w-6 bg-cyber-cyan shadow-[0_0_8px_#06b6d4]'
                    : 'w-1 bg-transparent'
                }`} 
              />
            </div>
          );
        })}
      </nav>
    </div>
  );
}

