import { useState, useEffect } from 'react';
import { 
  Sparkles, Sliders, Star, FolderOpen, RotateCcw,
  Cpu, Shield, Layers, Zap, Flame, AlertCircle
} from 'lucide-react';


interface LibraryItem {
  id: number;
  hdd_uuid: string;
  hdd_display_name?: string;
  name: string;
  relative_path: string;
  watch_status: string;
  rating: number | null;
  created_at: string;
  is_missing: boolean;
  is_active: boolean;
  cover_url?: string;
  tags?: string[];
}

interface HDD {
  hdd_uuid: string;
  display_name: string;
  is_active: boolean;
  movie_count: number;
}

interface TarotCardDef {
  id: string;
  name: string;
  title: string;
  label: string;
  meaning: string;
  color: string;
  aura: string;
  icon: string;
}

const CYBER_TAROT_DECK: TarotCardDef[] = [
  { id: 'fool', name: 'THE FOOL', title: '0. THE FOOL', label: 'Kẻ Khờ Khảo Khóa', meaning: 'Khởi đầu tiến trình mã nguồn mới đầy ẩn số', color: 'from-yellow-400 to-amber-500', aura: 'glow-yellow', icon: 'Sparkles' },
  { id: 'magician', name: 'THE MAGICIAN', title: 'I. THE MAGICIAN', label: 'Pháp Sư Mã Nguồn', meaning: 'Ý chí kiến tạo thế giới qua từng dòng lệnh', color: 'from-cyan-400 to-blue-600', aura: 'glow-cyan', icon: 'Cpu' },
  { id: 'priestess', name: 'THE HIGH PRIESTESS', title: 'II. THE HIGH PRIESTESS', label: 'Nữ Tư Tế Mạng', meaning: 'Lắng nghe trực giác bên trong vùng nhớ đệm', color: 'from-indigo-400 to-purple-600', aura: 'glow-violet', icon: 'Shield' },
  { id: 'empress', name: 'THE EMPRESS', title: 'III. THE EMPRESS', label: 'Nữ Hoàng Hệ Thống', meaning: 'Sự sinh sôi phát triển vượt bậc của dữ liệu', color: 'from-emerald-400 to-teal-600', aura: 'glow-emerald', icon: 'Layers' },
  { id: 'emperior', name: 'THE EMPEROR', title: 'IV. THE EMPEROR', label: 'Hoàng Đế Lệnh', meaning: 'Thiết lập trật tự kỷ luật vững chắc cho Kernel', color: 'from-red-500 to-rose-700', aura: 'glow-red', icon: 'Shield' },
  { id: 'hierophant', name: 'THE HIEROPHANT', title: 'V. THE HIEROPHANT', label: 'Đại Tư Tế Giao Thức', meaning: 'Truyền thống và nguyên lý giao thức cốt lõi', color: 'from-orange-400 to-red-600', aura: 'glow-orange', icon: 'Zap' },
  { id: 'lovers', name: 'THE LOVERS', title: 'VI. THE LOVERS', label: 'Cặp Đôi Băng Thông', meaning: 'Hòa hợp tuyệt đối và kết nối băng thông cực đại', color: 'from-pink-400 to-rose-600', aura: 'glow-pink', icon: 'Flame' },
  { id: 'chariot', name: 'THE CHARIOT', title: 'VII. THE CHARIOT', label: 'Cỗ Xe Lực Đẩy', meaning: 'Bứt tốc vượt rào cản bằng sức mạnh lượng tử', color: 'from-sky-400 to-blue-700', aura: 'glow-cyan', icon: 'Zap' },
  { id: 'hermit', name: 'THE HERMIT', title: 'IX. THE HERMIT', label: 'Kẻ Ẩn Dật Proxy', meaning: 'Rút lui vào máy chủ riêng để suy ngẫm sâu sắc', color: 'from-slate-400 to-gray-600', aura: 'glow-slate', icon: 'Shield' },
  { id: 'wheel', name: 'THE WHEEL OF FORTUNE', title: 'X. THE WHEEL OF FORTUNE', label: 'Vòng Quay Thuật Toán', meaning: 'Vòng tuần hoàn entropy không ngừng biến chuyển', color: 'from-amber-400 to-orange-500', aura: 'glow-yellow', icon: 'RotateCcw' },
  { id: 'tower', name: 'THE TOWER', title: 'XVI. THE TOWER', label: 'Tòa Tháp Cyber', meaning: 'Sự sụp đổ bất ngờ của bức tường lửa lỗi thời', color: 'from-red-600 to-purple-800', aura: 'glow-magenta', icon: 'AlertCircle' },
  { id: 'star', name: 'THE STAR', title: 'XVII. THE STAR', label: 'Ngôi Sao Bất Tận', meaning: 'Niềm hy vọng và năng lượng tái sinh dạt dào', color: 'from-teal-400 to-cyan-500', aura: 'glow-cyan', icon: 'Sparkles' },
  { id: 'moon', name: 'THE MOON', title: 'XVIII. THE MOON', label: 'Mặt Trăng Ảo Ảnh', meaning: 'Thực tại ảo mờ và nỗi sợ chưa được giải mật', color: 'from-violet-400 to-fuchsia-600', aura: 'glow-violet', icon: 'Layers' },
  { id: 'sun', name: 'THE SUN', title: 'XIX. THE SUN', label: 'Mặt Trời Lõi Nhân', meaning: 'Thành công rực rỡ và chân lý tối cao của hệ thống', color: 'from-yellow-400 to-orange-500', aura: 'glow-yellow', icon: 'Sparkles' },
  { id: 'world', name: 'THE WORLD', title: 'XXI. THE WORLD', label: 'Thế Giới Khởi Nguyên', meaning: 'Hoàn thiện chu trình kiến trúc và tự do tuyệt đối', color: 'from-fuchsia-500 to-purple-800', aura: 'glow-magenta', icon: 'Layers' },
];

export default function RandomPicker() {
  const [hdds, setHdds] = useState<HDD[]>([]);
  const [isShuffling, setIsShuffling] = useState(false);
  const [deckState, setDeckState] = useState<'idle' | 'shuffling' | 'fanned' | 'chosen'>('idle');
  const [chosenCardIndex, setChosenCardIndex] = useState<number | null>(null);
  const [rolledMovie, setRolledMovie] = useState<LibraryItem | null>(null);
  
  // Custom fanned cards selection
  const [currentDeck, setCurrentDeck] = useState<TarotCardDef[]>([]);
  const [hoveredCardIndex, setHoveredCardIndex] = useState<number | null>(null);
  const [infoIslandFocused, setInfoIslandFocused] = useState(false);

  // Filters State
  const [selectedHdds, setSelectedHdds] = useState<string[]>([]);
  const [onlyUnwatched, setOnlyUnwatched] = useState(true);
  const [minRating, setMinRating] = useState<number | 'all'>('all');

  // Decorative Dynamic Metrics State
  const [entropyRate, setEntropyRate] = useState(88.4);
  const [compatibility, setCompatibility] = useState(94.2);

  // Responsive Window Size Tracker
  const [windowSize, setWindowSize] = useState({
    width: typeof window !== 'undefined' ? window.innerWidth : 1200,
    height: typeof window !== 'undefined' ? window.innerHeight : 800
  });

  useEffect(() => {
    const handleResize = () => setWindowSize({
      width: window.innerWidth,
      height: window.innerHeight
    });
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const fetchHDDs = async () => {
    try {
      const res = await fetch('http://127.0.0.1:5000/api/hdds');
      if (res.ok) {
        const data = await res.json();
        // Keep active HDDs
        setHdds(data.filter((h: HDD) => h.is_active));
      }
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    fetchHDDs();
  }, []);

  // Update dynamic cyber stats based on selected options to look live and reactive
  useEffect(() => {
    const minRatingVal = minRating === 'all' ? 0 : Number(minRating);
    const newEntropy = 80 + (minRatingVal * 3.5) + (onlyUnwatched ? 4.2 : 0) + (selectedHdds.length * 2.1);
    const newCompat = 90 + (minRatingVal * 1.5) + (onlyUnwatched ? 2.8 : 0) - (selectedHdds.length * 1.5);
    setEntropyRate(Math.min(Number(newEntropy.toFixed(1)), 99.9));
    setCompatibility(Math.min(Number(newCompat.toFixed(1)), 100));
  }, [minRating, onlyUnwatched, selectedHdds]);

  const handleOpenFolder = async (item: LibraryItem) => {
    try {
      await fetch(`http://127.0.0.1:5000/api/items/${item.id}/open`, { method: 'POST' });
    } catch (err) {
      console.error(err);
    }
  };

  const toggleHddSelection = (uuid: string) => {
    setSelectedHdds(prev => 
      prev.includes(uuid) ? prev.filter(id => id !== uuid) : [...prev, uuid]
    );
  };

  const triggerTarotSpread = async () => {
    if (isShuffling) return;
    
    setIsShuffling(true);
    setDeckState('shuffling');
    setRolledMovie(null);
    setChosenCardIndex(null);

    // Shuffle and pick 5 unique tarot cards from the deck of 15
    const shuffledDeck = [...CYBER_TAROT_DECK].sort(() => 0.5 - Math.random());
    setCurrentDeck(shuffledDeck.slice(0, 5));

    try {
      const payload = {
        hdd_uuids: selectedHdds.length > 0 ? selectedHdds : undefined,
        include_missing: false,
        min_rating: minRating === 'all' ? undefined : Number(minRating),
        watch_statuses: onlyUnwatched ? ['UNWATCHED', 'WATCHING'] : undefined,
        exclude_recently_picked_count: 5
      };

      const res = await fetch('http://127.0.0.1:5000/api/random/pick', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();

      setTimeout(() => {
        setIsShuffling(false);
        if (res.ok && data.status === 'success') {
          setRolledMovie(data.item);
          setDeckState('fanned');
        } else {
          alert(data.message || "Không tìm thấy phim phù hợp với ma trận dữ liệu.");
          setDeckState('idle');
        }
      }, 2000); // 2s elegant cyber shuffle

    } catch (err) {
      setIsShuffling(false);
      alert("Lỗi kết nối tới máy chủ lưu trữ cục bộ.");
      setDeckState('idle');
    }
  };

  const handleCardClick = (idx: number) => {
    if (deckState !== 'fanned' || !rolledMovie) return;
    setChosenCardIndex(idx);
    setDeckState('chosen');
  };

  const resetDeck = () => {
    setDeckState('idle');
    setRolledMovie(null);
    setChosenCardIndex(null);
    setCurrentDeck([]);
  };

  // Determine border styles & glows based on Movie Rating (Gacha SSR/SR/R/N styling)
  const getRarityConfig = (rating: number | null | undefined) => {
    if (rating === 5) {
      return {
        label: 'SSR: TRANSCENDENT NODE',
        borderClass: 'p-[3px] bg-gradient-to-r from-red-500 via-yellow-500 via-green-500 via-blue-500 via-purple-500 to-red-500 bg-[length:400%_400%] animate-rainbow-fast animate-ssr-rainbow-glow',
        textGlow: 'text-rainbow font-black',
        glowColor: 'shadow-purple-500/50',
        stars: '★★★★★',
        isSSR: true
      };
    } else if (rating === 4) {
      return {
        label: 'SR: ELITE NODE',
        borderClass: 'p-[2.5px] bg-gradient-to-r from-cyber-cyan via-cyber-magenta to-cyber-cyan bg-[length:200%_200%] animate-glow-rotate shadow-[0_0_25px_rgba(217,70,239,0.4)]',
        textGlow: 'text-glow-magenta text-cyber-magenta',
        glowColor: 'shadow-cyber-magenta/40',
        stars: '★★★★☆',
        isSSR: false
      };
    } else if (rating === 3) {
      return {
        label: 'R: ADVANCED NODE',
        borderClass: 'p-[2px] bg-cyber-cyan shadow-[0_0_15px_rgba(6,182,212,0.35)]',
        textGlow: 'text-glow-cyan text-cyber-cyan',
        glowColor: 'shadow-cyber-cyan/30',
        stars: '★★★☆☆',
        isSSR: false
      };
    } else if (rating === 1 || rating === 2) {
      return {
        label: 'N: STANDARD NODE',
        borderClass: 'p-[2px] bg-cyber-green shadow-[0_0_10px_rgba(16,185,129,0.25)]',
        textGlow: 'text-cyber-green',
        glowColor: 'shadow-cyber-green/20',
        stars: rating === 2 ? '★★☆☆☆' : '★☆☆☆☆',
        isSSR: false
      };
    } else {
      // Unrated Movie: Treated as a mysterious matrix node (Holographic gold/yellow styling)
      return {
        label: 'MYSTIC NODE',
        borderClass: 'p-[2.5px] bg-gradient-to-r from-cyber-yellow via-amber-500 to-cyber-yellow bg-[length:200%_200%] animate-glow-rotate animate-mystic-gold-glow',
        textGlow: 'text-glow-yellow text-cyber-yellow',
        glowColor: 'shadow-cyber-yellow/40',
        stars: '☆☆☆☆☆',
        isSSR: false
      };
    }
  };

  const renderTarotIcon = (iconName: string, className: string) => {
    switch (iconName) {
      case 'Sparkles': return <Sparkles className={className} />;
      case 'Cpu': return <Cpu className={className} />;
      case 'Shield': return <Shield className={className} />;
      case 'Layers': return <Layers className={className} />;
      case 'Zap': return <Zap className={className} />;
      case 'Flame': return <Flame className={className} />;
      case 'RotateCcw': return <RotateCcw className={className} />;
      case 'AlertCircle': return <AlertCircle className={className} />;
      default: return <Sparkles className={className} />;
    }
  };

  // Sum of candidate nodes in selected or active HDD domains
  const calculateTotalPool = () => {
    if (selectedHdds.length > 0) {
      return hdds
        .filter(h => selectedHdds.includes(h.hdd_uuid))
        .reduce((sum, h) => sum + (h.movie_count || 0), 0);
    }
    return hdds.reduce((sum, h) => sum + (h.movie_count || 0), 0);
  };

  const rarityConfig = rolledMovie ? getRarityConfig(rolledMovie.rating) : null;

  return (
    <div className="absolute inset-0 w-full h-full flex flex-col items-center justify-between overflow-hidden bg-slate-950 p-6 select-none animate-fadeIn scanlines z-10">
      
      {/* 1. Full Viewport Spatial Animated Backdrop */}
      <div className="absolute inset-0 w-full h-full pointer-events-none z-0">
        
        {/* Pulsing deep magenta background nebula */}
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[700px] h-[700px] bg-cyber-magenta/5 rounded-full blur-[130px] animate-pulse-slow z-0"></div>
        <div className="absolute top-1/3 left-1/4 w-[400px] h-[400px] bg-cyber-cyan/5 rounded-full blur-[100px] animate-pulse z-0"></div>

        {/* Giant slowly rotating geometric magic circle/pentagram */}
        <div className="absolute inset-0 flex items-center justify-center opacity-[0.14] z-0">
          <svg className="w-[750px] h-[750px] sm:w-[950px] sm:h-[950px] text-cyber-cyan animate-spin-slow filter blur-[0.5px]" viewBox="0 0 100 100" fill="none" stroke="currentColor" strokeWidth="0.12">
            <circle cx="50" cy="50" r="48" strokeDasharray="3,3" />
            <circle cx="50" cy="50" r="46" />
            <polygon points="50,4 79,92 5,38 95,38 21,92" />
            <circle cx="50" cy="50" r="28" strokeDasharray="1,2" />
            <circle cx="50" cy="50" r="25" />
            <circle cx="50" cy="50" r="10" />
            <circle cx="50" cy="50" r="8" strokeDasharray="4,1" />
            {[...Array(12)].map((_, i) => (
              <line
                key={i}
                x1="50"
                y1="50"
                x2={50 + 46 * Math.cos((i * 30 * Math.PI) / 180)}
                y2={50 + 46 * Math.sin((i * 30 * Math.PI) / 180)}
                strokeDasharray="2,6"
              />
            ))}
          </svg>
        </div>

        {/* Ambient absolute vignette overlay */}
        <div className="absolute inset-0 bg-gradient-to-t from-black via-transparent to-black/85" />
      </div>

      {/* 2. Sleek Floating Top-Left Title Header */}
      <div className="absolute top-6 left-8 z-30 space-y-1">
        <div className="flex items-center gap-2 font-mono text-[9px] text-cyber-cyan font-bold tracking-[0.25em] uppercase">
          <span className="w-1.5 h-1.5 bg-cyber-cyan rounded-full animate-ping"></span>
          <span>TAROT DECIPHER MODULE ONLINE</span>
        </div>
        <h1 className="text-3xl font-extrabold text-cyber-header tracking-wider uppercase font-sans">
          CYBER <span className="text-cyber-magenta text-glow-magenta">TAROT</span> DECRYPTER
        </h1>
      </div>

      {/* Reset Deck option visible at top-right in spread states */}
      {deckState === 'fanned' && (
        <button 
          onClick={resetDeck}
          className="absolute top-6 right-8 px-4 py-2 border border-cyber-magenta/35 text-cyber-magenta bg-cyber-magenta/5 hover:bg-cyber-magenta/15 hover:border-cyber-magenta rounded-full text-[10px] font-mono font-bold flex items-center gap-2 transition-all cursor-pointer pointer-events-auto z-30"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          RESET DECK
        </button>
      )}

      {/* Cyber Movie Info Dynamic Island (Floating top-right) */}
      {deckState === 'chosen' && rolledMovie && (
        <div 
          onMouseEnter={() => setInfoIslandFocused(true)}
          onMouseLeave={() => setInfoIslandFocused(false)}
          className={`bg-black/95 border flex flex-col justify-between shadow-[0_0_30px_rgba(244,63,94,0.15)] absolute top-6 right-8 z-50 overflow-hidden origin-top-right transition-all duration-[400ms] ease-[cubic-bezier(0.16,1,0.3,1)] pointer-events-auto rounded-2xl ${
            infoIslandFocused 
              ? 'w-96 border-cyber-magenta/80 shadow-[0_0_35px_rgba(244,63,94,0.25)] p-5 h-auto' 
              : 'w-60 h-[38px] border-cyber-border/80 p-2 items-center justify-center cursor-pointer hover:border-cyber-magenta/50'
          }`}
        >
          {!infoIslandFocused ? (
            <div className="w-full flex items-center justify-between gap-2.5 select-none h-full px-1">
              <div className="flex items-center gap-1.5 min-w-0">
                <span className="w-1.5 h-1.5 bg-cyber-magenta rounded-full animate-ping shrink-0" />
                <span className="text-[8px] font-mono font-bold tracking-wider text-cyber-magenta uppercase shrink-0">
                  DECIPHERED
                </span>
              </div>
              <span className="text-[9px] font-mono text-cyber-header/80 truncate w-32 uppercase font-extrabold text-right block leading-none">
                {rolledMovie.name}
              </span>
            </div>
          ) : (
            <div className="flex flex-col gap-4 animate-fadeIn">
              {/* Header */}
              <div className="flex items-start justify-between gap-4 border-b border-cyber-border/40 pb-2">
                <div className="space-y-0.5">
                  <span className={`text-[8px] font-mono font-black uppercase tracking-widest ${rarityConfig?.textGlow}`}>
                    {rarityConfig?.label}
                  </span>
                  <h4 className="text-sm font-black text-cyber-header text-glow-cyan leading-tight uppercase tracking-wide">
                    {rolledMovie.name}
                  </h4>
                </div>
                <span className="px-2 py-0.5 bg-cyber-green/10 border border-cyber-green/30 text-cyber-green text-[9px] font-black rounded uppercase tracking-wider h-fit">
                  {rolledMovie.watch_status}
                </span>
              </div>

              {/* Grid Meta details */}
              <div className="grid grid-cols-2 gap-3 text-[9px] font-mono">
                <div className="space-y-0.5">
                  <span className="text-cyber-text/40 block">CABINET LOCATION</span>
                  <span className="text-cyber-header font-bold truncate block">{rolledMovie.hdd_display_name?.toUpperCase()}</span>
                </div>
                <div className="space-y-0.5">
                  <span className="text-cyber-text/40 block">USER STARS RATING</span>
                  <div className={`flex items-center gap-1 ${rolledMovie.rating === 5 ? 'text-rainbow fill-current font-black' : 'text-cyber-yellow'}`}>
                    {rolledMovie.rating ? (
                      <>
                        <div className="flex">
                          {[...Array(5)].map((_, i) => (
                            <Star key={i} className={`w-3 h-3 ${rolledMovie.rating === 5 ? 'fill-current' : (i < Number(rolledMovie.rating) ? 'fill-cyber-yellow' : 'text-cyber-border')}`} />
                          ))}
                        </div>
                        <span className={`font-black text-[8px] ${rolledMovie.rating === 5 ? 'text-rainbow' : ''}`}>({rolledMovie.rating}/5)</span>
                      </>
                    ) : (
                      <span className="text-cyber-text/30 font-semibold uppercase">UNRATED SCHEMA</span>
                    )}
                  </div>
                </div>
              </div>

              {/* Path info */}
              <div className="space-y-0.5 font-mono text-[8px]">
                <span className="text-cyber-text/40 block">RELATIVE ENCRYPTION PATH</span>
                <span className="block bg-black/50 border border-cyber-border/30 rounded p-2 text-cyber-header truncate font-semibold">
                  {rolledMovie.relative_path}
                </span>
              </div>

              {/* Actions inside Island */}
              <div className="flex items-center gap-2 pt-2 border-t border-cyber-border/20">
                <button
                  onClick={() => handleOpenFolder(rolledMovie)}
                  className="flex-1 flex items-center justify-center gap-1.5 py-2 bg-cyber-cyan hover:bg-cyber-cyan/95 text-black font-extrabold rounded-lg text-[10px] font-mono transition-all cursor-pointer shadow-[0_0_15px_rgba(6,182,212,0.2)]"
                >
                  <FolderOpen className="w-3.5 h-3.5" />
                  LAUNCH FOLDER
                </button>
                
                <button
                  onClick={triggerTarotSpread}
                  className="px-4 py-2 border border-cyber-magenta text-cyber-magenta hover:bg-cyber-magenta/10 font-bold rounded-lg text-[10px] font-mono transition-all cursor-pointer"
                >
                  ROLL AGAIN
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 3. Main Central Tarot Stage Area */}
      <div className="flex-1 w-full flex flex-col items-center justify-center z-20">
        
        {/* IDLE State Viewport */}
        {deckState === 'idle' && (
          <div className="text-center space-y-6 max-w-md mx-auto pointer-events-auto animate-scaleUp">
            <div className="relative inline-flex p-6 bg-cyber-card/60 border border-cyber-border rounded-2xl shadow-[0_15px_40px_rgba(0,0,0,0.8)] glow-cyan select-none">
              <Sparkles className="w-16 h-16 text-cyber-cyan text-glow-cyan animate-pulse" />
              {/* Decorative corner grid markers */}
              <div className="absolute top-1.5 left-1.5 w-2 h-2 border-t border-l border-cyber-cyan/40"></div>
              <div className="absolute top-1.5 right-1.5 w-2 h-2 border-t border-r border-cyber-cyan/40"></div>
              <div className="absolute bottom-1.5 left-1.5 w-2 h-2 border-b border-l border-cyber-cyan/40"></div>
              <div className="absolute bottom-1.5 right-1.5 w-2 h-2 border-b border-r border-cyber-cyan/40"></div>
            </div>

            <div className="space-y-2">
              <h3 className="font-extrabold text-cyber-header text-lg tracking-widest font-mono uppercase">
                COGNITIVE MATRIX ARMED
              </h3>
              <p className="text-cyber-text/60 text-xs font-mono max-w-[340px] mx-auto leading-relaxed">
                Độ lệch entropy ổn định. Nhấn nút "Trải bài" bên dưới để xáo trộn ma trận và bốc thẻ số mệnh của bạn.
              </p>
            </div>

            <button 
              onClick={triggerTarotSpread}
              className="px-8 py-3.5 bg-gradient-to-r from-cyber-magenta to-cyber-cyan hover:from-cyber-magenta hover:to-cyber-cyan text-white font-extrabold rounded-full shadow-[0_0_25px_rgba(217,70,239,0.35)] hover:shadow-[0_0_35px_rgba(217,70,239,0.55)] text-xs uppercase font-mono tracking-widest transition-all duration-300 transform hover:-translate-y-0.5 cursor-pointer"
            >
              TRẢI BÀI ĐỊNH MỆNH
            </button>
          </div>
        )}

        {/* SHUFFLING State Stack */}
        {deckState === 'shuffling' && (
          <div className="text-center space-y-6 animate-fadeIn">
            {/* Shuffling elastic card deck */}
            <div className="relative w-[210px] aspect-[2/3.2] mx-auto h-[336px] flex items-center justify-center">
              {[...Array(5)].map((_, i) => (
                <div 
                  key={i} 
                  className={`absolute w-full h-full bg-cyber-card border-2 border-cyber-border rounded-xl shadow-2xl flex flex-col justify-between p-4 ${
                    i % 2 === 0 ? 'animate-shuffle-left' : 'animate-shuffle-right'
                  }`}
                  style={{ 
                    animationDelay: `${i * 120}ms`,
                    transform: `translateZ(${-i * 10}px)`,
                    opacity: 0.9 - (i * 0.1)
                  }}
                >
                  <div className="flex justify-between items-center text-[8px] font-mono text-cyber-text/30">
                    <span>0x0{i + 1}</span>
                    <span>DEC_SYS</span>
                  </div>
                  <div className="w-10 h-10 border border-cyber-border rounded-full flex items-center justify-center bg-black/40 mx-auto">
                    <Sparkles className="w-5 h-5 text-cyber-cyan animate-pulse" />
                  </div>
                  <div className="text-center font-mono text-[7px] text-cyber-text/20 uppercase tracking-widest">
                    Media Vault v2
                  </div>
                </div>
              ))}
              {/* Matrix scanline sweep effect across shuffling stack */}
              <div className="absolute inset-0 bg-gradient-to-b from-transparent via-cyber-cyan/15 to-transparent w-full h-8 blur-md rounded animate-pulse" />
            </div>
            <div className="font-mono text-xs font-black text-cyber-cyan text-glow-cyan uppercase animate-pulse tracking-[0.2em]">
              SCRAMBLING MATRIX ENTROPY KEYS...
            </div>
          </div>
        )}

        {/* FANNED / CHOSEN Spread Layout */}
        {(deckState === 'fanned' || deckState === 'chosen') && currentDeck.length > 0 && rolledMovie && (
          <div className="w-full flex flex-col items-center justify-center gap-10 py-4 -mt-16 sm:-mt-24 z-20">
            
            {deckState === 'fanned' && (
              <div className="text-center animate-fadeIn space-y-1 select-none pointer-events-none">
                <h3 className="text-lg font-mono font-black tracking-[0.2em] text-cyber-cyan text-glow-cyan uppercase">
                  CHOOSE YOUR DESTINY CARD
                </h3>
                <p className="text-[11px] font-mono text-cyber-text/60">
                  Rê chuột để cảm nhận luồng điện. Nhấp chuột vào bất kỳ tấm thẻ nào để lật bài số phận.
                </p>
              </div>
            )}

             {/* Cards Horizontal Arc Fan */}
             {(() => {
               // Fluid card width based on reactive screen dimensions to prevent hard lock-ins
               const preferredWidth = windowSize.width * 0.18; // 18% of viewport width
               // Aspect ratio height = width * 1.6. Keep card height under 52% of viewport height
               const maxHeightWidthLimit = (windowSize.height * 0.52) / 1.6;

               // Width clamps fluidly between 160px and 330px
               const cardWidth = Math.min(
                 Math.max(preferredWidth, 160), 
                 330, 
                 maxHeightWidthLimit
               );

               // Fluid font sizes proportional to cardWidth
               const fontSizeMeta = Math.max(cardWidth * 0.026, 7.5); // 0x01, SYS_DECRYPT
               const fontSizeTitle = Math.max(cardWidth * 0.044, 11); // THE FOOL, movie name
               const fontSizeSubtitle = Math.max(cardWidth * 0.034, 9); // Subtitles, ratings
               const fontSizeQuote = Math.max(cardWidth * 0.028, 7.5); // Meaning quote

               // Fluid icon sizes proportional to cardWidth
               const iconSize = Math.max(cardWidth * 0.16, 32);
               const innerIconSize = Math.max(cardWidth * 0.08, 16);

               // Fluid horizontal spread step based on dynamic card width to maintain perfect overlapping
               const stepX = cardWidth * 0.58;

               // Dynamic height of the parent container to house the card and prevent vertical clipping
               const containerHeight = cardWidth * 1.6 * 1.25;

               return (
                 <div 
                   className="relative w-full max-w-7xl flex items-center justify-center px-4 z-20 transition-all duration-300"
                   style={{ height: `${containerHeight}px` }}
                 >
                   {currentDeck.map((card, idx) => {
                     const isChosen = chosenCardIndex === idx;
                     const hasBeenRevealed = deckState === 'chosen';
                     const isHovered = hoveredCardIndex === idx;

                     // Arc Math progression (indices: 0, 1, 2, 3, 4)
                     // center index = 2. Angle step = 6.5deg. Arc displacement = 8px.
                     const centerIdx = 2;
                     const rotAngle = (idx - centerIdx) * 6.5;
                     const transY = Math.abs(idx - centerIdx) * 8;
                     const transX = (idx - centerIdx) * stepX;

                     // Card transformations using explicit translateX
                     let transformStyle = `translateX(${transX}px) rotate(${rotAngle}deg) translateY(${transY}px) translateZ(0)`;
                     if (deckState === 'fanned' && isHovered) {
                       // Hover displacement elevates card upward, straightens rotation, and keeps its X step
                       transformStyle = `translateX(${transX}px) rotate(${rotAngle * 0.4}deg) translateY(${transY - 45}px) scale(1.1) translateZ(60px)`;
                     } else if (hasBeenRevealed) {
                       if (isChosen) {
                         // Center the chosen card and scale it up to 1.3x size
                         transformStyle = `translateX(0px) scale(1.3) translateY(-25px) translateZ(120px)`;
                       } else {
                         // Peripheral cards push further outward, shrink, and fade away to focus on center
                         const escapeX = transX * 1.4;
                         transformStyle = `translateX(${escapeX}px) rotate(${rotAngle * 1.2}deg) translateY(${transY + 40}px) scale(0.65) opacity-8 pointer-events-none`;
                       }
                     }

                     return (
                       <div 
                         key={card.id}
                         onMouseEnter={() => deckState === 'fanned' && setHoveredCardIndex(idx)}
                         onMouseLeave={() => setHoveredCardIndex(null)}
                         onClick={() => handleCardClick(idx)}
                         className={`absolute left-1/2 -translate-x-1/2 card-wrapper-shine aspect-[2/3.2] cursor-pointer transition-all duration-[600ms] ease-[cubic-bezier(0.25,1,0.5,1)] perspective-1000 ${
                           isChosen ? 'is-chosen-shine' : ''
                         } ${
                           hasBeenRevealed && !isChosen ? 'opacity-10 pointer-events-none scale-90' : 'pointer-events-auto'
                         }`}
                         style={{
                           width: `${cardWidth}px`,
                           transform: transformStyle,
                           zIndex: isChosen ? 50 : isHovered ? 30 : 10 - Math.abs(idx - centerIdx)
                         }}
                       >
                    
                    {/* Hover Floating Mini Tooltip (Fanned only) */}
                    {deckState === 'fanned' && isHovered && (
                      <div className="absolute -top-10 left-1/2 -translate-x-1/2 px-2.5 py-1 bg-black/90 border border-cyber-cyan text-[8px] font-mono text-cyber-cyan rounded shadow-lg whitespace-nowrap tracking-wider animate-fadeIn select-none pointer-events-none">
                        [ COGNITIVE FLUX: {90 + idx * 2.3}% ]
                      </div>
                    )}

                    {/* Card Inner frame supporting lật bài Y-axis 3D */}
                    <div 
                      className={`w-full h-full rounded-2xl transition-all duration-[750ms] transform style-3d relative ${
                        isChosen && hasBeenRevealed 
                          ? rarityConfig?.borderClass 
                          : `p-[2px] bg-cyber-border hover:bg-cyber-cyan border-cyber-border hover:border-cyber-cyan shadow-[0_10px_25px_rgba(0,0,0,0.7)]`
                      }`}
                      style={{
                        transform: isChosen && hasBeenRevealed ? 'rotateY(180deg)' : 'none'
                      }}
                    >
                      
                      {/* CARD FRONT (Back of physical card - face down) */}
                      <div className="absolute inset-0 bg-slate-950/95 rounded-[14px] p-4 flex flex-col justify-between backface-hidden z-10 border border-cyber-border/40 overflow-hidden">
                        
                        {/* Holographic Glossy Shine Overlay */}
                        <div className="holographic-shine-element" />
                        
                        {/* Background subtle neon matrix trace lines */}
                        <div className="absolute inset-0 bg-cyber-card-hover/10 pointer-events-none z-0" />
                        
                        {/* Circuit decoration dots */}
                        <div className="absolute top-2 left-2 w-1.5 h-1.5 rounded-full bg-cyber-border" />
                        <div className="absolute top-2 right-2 w-1.5 h-1.5 rounded-full bg-cyber-border" />
                        <div className="absolute bottom-2 left-2 w-1.5 h-1.5 rounded-full bg-cyber-border" />
                        <div className="absolute bottom-2 right-2 w-1.5 h-1.5 rounded-full bg-cyber-border" />

                        {/* Top circuit lines */}
                        <div className="flex justify-between items-center font-mono text-cyber-text/40 z-10" style={{ fontSize: `${fontSizeMeta}px` }}>
                          <span>0x0{idx + 1}</span>
                          <span>SYS_DECRYPT</span>
                        </div>

                        {/* Inner Cyber sigil icon */}
                        <div className="my-auto flex flex-col items-center gap-2.5 select-none z-10">
                          <div 
                            className="border border-cyber-border rounded-full flex items-center justify-center bg-black/60 shadow-inner group-hover:border-cyber-cyan transition-colors"
                            style={{ width: `${iconSize}px`, height: `${iconSize}px` }}
                          >
                            <div style={{ width: `${innerIconSize}px`, height: `${innerIconSize}px` }}>
                              {renderTarotIcon(card.icon, "w-full h-full text-cyber-cyan text-glow-cyan")}
                            </div>
                          </div>
                          
                          <span className="font-mono font-black tracking-widest text-cyber-header uppercase text-center" style={{ fontSize: `${fontSizeTitle}px` }}>
                            {card.name}
                          </span>
                          
                          <span className="font-mono text-cyber-cyan tracking-wider font-semibold text-center" style={{ fontSize: `${fontSizeSubtitle}px` }}>
                            {card.label}
                          </span>

                          <p className="font-mono text-cyber-text/40 text-center leading-relaxed italic" style={{ fontSize: `${fontSizeQuote}px`, maxWidth: `${cardWidth * 0.75}px` }}>
                            "{card.meaning}"
                          </p>
                        </div>

                        {/* Bottom logo */}
                        <div className="text-center font-mono text-cyber-text/30 uppercase tracking-widest z-10" style={{ fontSize: `${fontSizeMeta}px` }}>
                          Media Vault v2
                        </div>
                      </div>

                      {/* CARD BACK (Front of physical card - face up) */}
                      <div 
                        className={`absolute inset-0 bg-slate-950 rounded-[14px] overflow-hidden backface-hidden rotate-y-180 z-20 flex flex-col justify-between border border-transparent transition-opacity duration-300 ${
                          isChosen && hasBeenRevealed ? 'opacity-100 pointer-events-auto' : 'opacity-0 pointer-events-none'
                        }`}
                        style={{ transform: 'rotateY(180deg)' }}
                      >
                        {/* Holographic Glossy Shine Overlay */}
                        <div className="holographic-shine-element" />

                        {rolledMovie && rarityConfig && (
                          <>
                            {/* Image cover background */}
                            {rolledMovie.cover_url ? (
                              <img 
                                src={rolledMovie.cover_url} 
                                alt={rolledMovie.name} 
                                className="absolute inset-0 w-full h-full object-cover z-0" 
                              />
                            ) : (
                              /* Dark procedural placeholder grid */
                              <div className="absolute inset-0 bg-gradient-to-br from-cyber-card-hover to-black z-0 flex items-center justify-center">
                                <Sparkles className="w-12 h-12 text-cyber-border/40 animate-pulse" />
                              </div>
                            )}
                            
                            {/* Cybernetic overlay gradient */}
                            <div className="absolute inset-0 bg-gradient-to-b from-black/85 via-black/40 to-black z-10" />

                            {/* Top gacha rating details badge */}
                            <div className="p-3 z-20 flex justify-between items-center">
                              <span className={`font-mono font-black border px-2 py-0.5 rounded ${rarityConfig.textGlow} ${rarityConfig.isSSR ? 'border-none bg-black/75' : 'border-current bg-black/60'} tracking-wider`} style={{ fontSize: `${fontSizeMeta}px` }}>
                                {rarityConfig.label}
                              </span>
                              <div className={`flex items-center font-mono bg-black/60 px-1.5 py-0.5 rounded border ${
                                rarityConfig.isSSR 
                                  ? 'border-purple-500/30 text-rainbow font-black' 
                                  : 'border-cyber-yellow/20 text-cyber-yellow text-glow-yellow'
                              }`} style={{ fontSize: `${fontSizeSubtitle}px` }}>
                                <span className="font-extrabold tracking-wider">{rarityConfig.stars}</span>
                              </div>
                            </div>

                            {/* Film title bottom wrap */}
                            <div className="p-4 pt-12 z-20 space-y-1.5 bg-gradient-to-t from-black via-black/95 to-transparent">
                              <h4 className="font-extrabold text-glow-cyan text-cyber-header leading-tight line-clamp-3 uppercase tracking-wide" style={{ fontSize: `${fontSizeTitle}px` }}>
                                {rolledMovie.name}
                              </h4>
                              
                              <div className="flex justify-between items-center font-mono text-cyber-text/50" style={{ fontSize: `${fontSizeSubtitle}px` }}>
                                <span>DOM: {rolledMovie.hdd_display_name?.toUpperCase()}</span>
                                <span className="text-cyber-green uppercase font-semibold">{rolledMovie.watch_status}</span>
                              </div>
                            </div>
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          );
        })()}

          </div>
        )}

      </div>

      {/* 4. FLOATING SYMMETRICAL HUD PANELS (Bottom Left & Bottom Right) */}
      
      {/* POSITION 1 (Bottom Left): COMPACT FILTER DESIGN PANEL */}
      {deckState !== 'chosen' && (
        <div className="absolute bottom-6 left-8 w-[380px] pointer-events-auto z-30 animate-fadeIn">
          <div className="bg-black/75 backdrop-blur-xl border border-cyber-border/90 rounded-2xl p-5 space-y-4 shadow-[0_15px_35px_rgba(0,0,0,0.8)] border-b-2 border-b-cyber-border">
            
            <div className="flex items-center justify-between border-b border-cyber-border/40 pb-2">
              <h3 className="font-extrabold text-cyber-header flex items-center gap-2 text-sm uppercase tracking-wider font-mono">
                <Sliders className="w-4 h-4 text-cyber-magenta" />
                DECISION ENGINE
              </h3>
              <span className="text-[9px] font-mono text-cyber-text/40">[ CONFIG ]</span>
            </div>

            <div className="space-y-4">
              
              {/* Unwatched toggle */}
              <label className="flex items-center justify-between gap-4 p-2.5 bg-slate-950/60 border border-cyber-border hover:border-cyber-magenta/20 rounded-lg cursor-pointer select-none text-[11px] font-bold text-cyber-text transition-all">
                <span className="space-y-0.5">
                  <span className="block text-cyber-header uppercase tracking-wider">UNWATCHED ONLY</span>
                  <span className="block text-[9px] text-cyber-text/40 font-normal font-mono">Exclude completed nodes.</span>
                </span>
                <input 
                  type="checkbox" 
                  disabled={deckState === 'shuffling'}
                  checked={onlyUnwatched} 
                  onChange={(e) => setOnlyUnwatched(e.target.checked)}
                  className="rounded border-cyber-border bg-slate-950 text-cyber-magenta focus:ring-0 focus:ring-offset-0 w-4 h-4 cursor-pointer"
                />
              </label>

              {/* Minimum star ratings */}
              <div className="space-y-2">
                <label className="block text-[9px] font-mono font-bold tracking-widest text-cyber-text/50 uppercase">
                  MINIMUM USER STAR RATING
                </label>
                <div className="grid grid-cols-5 gap-1.5">
                  {['all', '1', '2', '3', '4'].map(rating => (
                    <button
                      key={rating}
                      type="button"
                      disabled={deckState === 'shuffling'}
                      onClick={() => setMinRating(rating === 'all' ? 'all' : Number(rating))}
                      className={`py-1.5 rounded font-mono font-bold text-[10px] border transition-all cursor-pointer ${
                        (rating === 'all' && minRating === 'all') || (minRating !== 'all' && Number(rating) === minRating)
                          ? 'border-cyber-magenta text-cyber-magenta bg-cyber-magenta/5 font-extrabold shadow-[0_0_10px_rgba(217,70,239,0.25)]'
                          : 'border-cyber-border text-cyber-text hover:border-cyber-text/30 bg-black/25'
                      }`}
                    >
                      {rating === 'all' ? 'ANY' : `${rating}★+`}
                    </button>
                  ))}
                </div>
              </div>

              {/* HDD selections */}
              {hdds.length > 0 && (
                <div className="space-y-2">
                  <label className="block text-[9px] font-mono font-bold tracking-widest text-cyber-text/50 uppercase">
                    RESTRICT DISK DOMAINS
                  </label>
                  <div className="max-h-24 overflow-y-auto border border-cyber-border/80 rounded-lg bg-slate-950/60 p-2.5 space-y-1.5">
                    {hdds.map(h => (
                      <label key={h.hdd_uuid} className="flex items-center gap-2.5 text-[10px] font-mono text-cyber-text hover:text-cyber-header cursor-pointer select-none">
                        <input 
                          type="checkbox" 
                          disabled={deckState === 'shuffling'}
                          checked={selectedHdds.includes(h.hdd_uuid)} 
                          onChange={() => toggleHddSelection(h.hdd_uuid)}
                          className="rounded border-cyber-border bg-slate-950 text-cyber-magenta focus:ring-0 focus:ring-offset-0 w-3.5 h-3.5"
                        />
                        <span className="truncate uppercase">{h.display_name}</span>
                      </label>
                    ))}
                  </div>
                </div>
              )}

            </div>
          </div>
        </div>
      )}

      {/* POSITION 2 (Bottom Right): SYSTEM STATS MATRIX PANEL */}
      {deckState !== 'chosen' && (
        <div className="absolute bottom-6 right-8 w-[380px] pointer-events-auto z-30 animate-fadeIn">
          <div className="bg-black/75 backdrop-blur-xl border border-cyber-border/90 rounded-2xl p-5 space-y-4 shadow-[0_15px_35px_rgba(0,0,0,0.8)] border-b-2 border-b-cyber-border">
            
            <div className="flex items-center justify-between border-b border-cyber-border/40 pb-2">
              <h3 className="font-extrabold text-cyber-header flex items-center gap-2 text-sm uppercase tracking-wider font-mono">
                <Cpu className="w-4 h-4 text-cyber-cyan" />
                MATRIX STATS ANALYSER
              </h3>
              <span className="text-[9px] font-mono text-cyber-cyan font-bold animate-pulse">[ RUNNING ]</span>
            </div>

            <div className="space-y-4 font-mono text-[10px]">
              
              {/* Active pool counters */}
              <div className="grid grid-cols-2 gap-2.5 bg-slate-950/60 p-3 rounded-lg border border-cyber-border/50">
                <div className="space-y-0.5">
                  <span className="text-cyber-text/40 block text-[9px] uppercase">ACTIVE POOL</span>
                  <span className="text-cyber-header text-[15px] font-black text-glow-cyan">{calculateTotalPool()} NODES</span>
                </div>
                <div className="space-y-0.5 text-right">
                  <span className="text-cyber-text/40 block text-[9px] uppercase">CABINETS ACTIVE</span>
                  <span className="text-cyber-cyan text-[15px] font-black">{hdds.length} ACTIVE</span>
                </div>
              </div>

              {/* Dynamic diagnostic meters */}
              <div className="space-y-3">
                <div className="space-y-1">
                  <div className="flex justify-between items-center text-[9px]">
                    <span className="text-cyber-text/50 uppercase">DECIPHER ENTROPY MATRIX</span>
                    <span className="text-cyber-cyan font-bold">{entropyRate}%</span>
                  </div>
                  <div className="w-full bg-cyber-card rounded-full h-1.5 overflow-hidden border border-cyber-border/30">
                    <div 
                      className="bg-cyber-cyan h-full transition-all duration-500 shadow-[0_0_8px_#06b6d4]" 
                      style={{ width: `${entropyRate}%` }}
                    />
                  </div>
                </div>

                <div className="space-y-1">
                  <div className="flex justify-between items-center text-[9px]">
                    <span className="text-cyber-text/50 uppercase">COGNITIVE COMPATIBILITY</span>
                    <span className="text-cyber-magenta font-bold">{compatibility}%</span>
                  </div>
                  <div className="w-full bg-cyber-card rounded-full h-1.5 overflow-hidden border border-cyber-border/30">
                    <div 
                      className="bg-cyber-magenta h-full transition-all duration-500 shadow-[0_0_8px_#d946ef]" 
                      style={{ width: `${compatibility}%` }}
                    />
                  </div>
                </div>
              </div>

              {/* Active cabinet status badges */}
              <div className="space-y-2 pt-1">
                <span className="block text-[9px] text-cyber-text/40 font-bold uppercase tracking-wider">HDD CHANNEL METADATA</span>
                <div className="grid grid-cols-2 gap-2 max-h-20 overflow-y-auto pr-1">
                  {hdds.map(h => (
                    <div 
                      key={h.hdd_uuid}
                      className="flex items-center justify-between bg-black/35 px-2.5 py-1.5 border border-cyber-border/60 rounded text-[9.5px] uppercase truncate"
                    >
                      <span className="text-cyber-header truncate max-w-[90px]">{h.display_name}</span>
                      <div className="flex items-center gap-1.5">
                        <span className="text-cyber-text/40 text-[8px]">{h.movie_count || 0}N</span>
                        <span className="w-1.5 h-1.5 bg-cyber-green rounded-full shadow-[0_0_5px_#10b981]"></span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

            </div>
          </div>
        </div>
      )}

    </div>
  );
}
