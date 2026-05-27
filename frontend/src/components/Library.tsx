import { useState, useEffect, useRef } from 'react';
import type { FormEvent } from 'react';
import {
  Search, HardDrive, Eye, Star, FolderOpen,
  ChevronLeft, ChevronRight, Film, Calendar,
  Upload, Link, Loader2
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
  cover_image_path?: string;
  cover_url?: string;
  tags?: string[];
}

interface HDD {
  hdd_uuid: string;
  display_name: string;
}

interface LibraryProps {
  initialHddUuid?: string;
}

export default function Library({ initialHddUuid }: LibraryProps) {
  const [items, setItems] = useState<LibraryItem[]>([]);
  const [shuffledPool, setShuffledPool] = useState<LibraryItem[]>([]);
  const [activeIndex, setActiveIndex] = useState(0);
  const [flipDirection, setFlipDirection] = useState<'left' | 'right' | null>(null);
  const flipTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [hdds, setHdds] = useState<HDD[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Filters State (Embedded in Dynamic Island)
  const [searchText, setSearchText] = useState('');
  const [selectedHdd, setSelectedHdd] = useState(initialHddUuid || 'all');
  const [watchFilter, setWatchFilter] = useState('all');
  const [activeOnly, setActiveOnly] = useState(false);
  const [includeMissing, setIncludeMissing] = useState(true);

  // Dynamic Island Focus / Expand State
  const [islandFocused, setIsIslandFocused] = useState(false);
  const [expandedContentVisible, setExpandedContentVisible] = useState(false);

  useEffect(() => {
    if (islandFocused) {
      // Trigger slow elegant reveal after the pill finishes expanding (approx 950ms)
      const timer = setTimeout(() => {
        setExpandedContentVisible(true);
      }, 950);
      return () => clearTimeout(timer);
    } else {
      setExpandedContentVisible(false);
    }
  }, [islandFocused]);

  // Cover Image Binder Drawer State
  const [coverUrlInput, setCoverUrlInput] = useState('');
  const [isUploadingCover, setIsUploadingCover] = useState(false);

  // Card Flip / Decrypt Glitch State
  const [isCenterDragOver, setIsCenterDragOver] = useState(false);

  // Responsive 3D sizing
  const [windowWidth, setWindowWidth] = useState(window.innerWidth);

  const lastScrollTime = useRef(0);
  const isDragging = useRef(false);
  const startX = useRef(0);

  useEffect(() => {
    const handleResize = () => setWindowWidth(window.innerWidth);
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const fetchHDDs = async () => {
    try {
      const res = await fetch('http://127.0.0.1:5000/api/hdds');
      if (res.ok) {
        const data = await res.json();
        setHdds(data);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const fetchItems = async () => {
    setIsLoading(true);
    try {
      const payload = {
        search_text: searchText || undefined,
        hdd_uuid: selectedHdd === 'all' ? undefined : selectedHdd,
        active_only: activeOnly,
        include_missing: includeMissing,
        page_size: 150, // Grab a large pool to make infinite rotating carousel rich and robust
        page: 1
      };

      const res = await fetch('http://127.0.0.1:5000/api/items', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (res.ok) {
        const data = await res.json();
        let filteredItems = data.items;
        if (watchFilter !== 'all') {
          filteredItems = data.items.filter((item: LibraryItem) => item.watch_status === watchFilter);
        }
        setItems(filteredItems);
      }
    } catch (err) {
      console.error("Error loading library catalog:", err);
    } finally {
      setIsLoading(false);
    }
  };

  // Initial mount load
  useEffect(() => {
    fetchHDDs();
  }, []);

  // Reload catalog when filters change
  useEffect(() => {
    fetchItems();
  }, [selectedHdd, watchFilter, activeOnly, includeMissing]);

  // Shuffles items pool on new query results to guarantee random 5 initially
  useEffect(() => {
    if (items.length > 0) {
      const pool = [...items].sort(() => Math.random() - 0.5);
      setShuffledPool(pool);
      setActiveIndex(0);
    } else {
      setShuffledPool([]);
    }
  }, [items]);

  const handleSearchSubmit = (e: FormEvent) => {
    e.preventDefault();
    fetchItems();
  };

  const handleOpenFolder = async (item: LibraryItem) => {
    try {
      await fetch(`http://127.0.0.1:5000/api/items/${item.id}/open`, { method: 'POST' });
    } catch (err) {
      console.error("Error opening explorer:", err);
    }
  };

  const handleUpdateWatchStatus = async (item: LibraryItem, status: string) => {
    try {
      const res = await fetch(`http://127.0.0.1:5000/api/items/${item.id}/watch`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ watch_status: status })
      });
      if (res.ok) {
        setShuffledPool(prev => prev.map(i => i.id === item.id ? { ...i, watch_status: status } : i));
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleUpdateRating = async (item: LibraryItem, rating: number | null) => {
    try {
      const res = await fetch(`http://127.0.0.1:5000/api/items/${item.id}/rating`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ rating })
      });
      if (res.ok) {
        setShuffledPool(prev => prev.map(i => i.id === item.id ? { ...i, rating } : i));
      }
    } catch (err) {
      console.error(err);
    }
  };

  const uploadCoverBase64 = async (base64String: string, itemId: number) => {
    setIsUploadingCover(true);
    try {
      const res = await fetch(`http://127.0.0.1:5000/api/items/${itemId}/cover`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image_base64: base64String })
      });
      if (res.ok) {
        const data = await res.json();
        // Update local cover URLs smoothly
        const updatedUrl = `http://127.0.0.1:5000/api/items/${itemId}/cover-image?t=${Date.now()}`;
        setShuffledPool(prev => prev.map(i => i.id === itemId ? {
          ...i,
          cover_image_path: data.cover_image_path,
          cover_url: updatedUrl
        } : i));
      } else {
        const errData = await res.json();
        alert(errData.detail || "Could not upload cover image.");
      }
    } catch (err) {
      console.error(err);
      alert("Error saving cover image to movie folder.");
    } finally {
      setIsUploadingCover(false);
    }
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>, itemId: number) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onloadend = () => {
      uploadCoverBase64(reader.result as string, itemId);
    };
    reader.readAsDataURL(file);
  };

  const handleUrlUpload = async (itemId: number) => {
    if (!coverUrlInput.trim()) return;
    setIsUploadingCover(true);
    try {
      const response = await fetch(coverUrlInput);
      const blob = await response.blob();
      const reader = new FileReader();
      reader.onloadend = () => {
        uploadCoverBase64(reader.result as string, itemId);
        setCoverUrlInput('');
      };
      reader.readAsDataURL(blob);
    } catch (err) {
      console.error("CORS block: trying absolute save", err);
      alert("Direct URL load failed due to CORS security policies on the hosting site. Save the image locally first and drag it onto the card details below!");
    } finally {
      setIsUploadingCover(false);
    }
  };



  const getPosterGradient = (id: number) => {
    const gradients = [
      'from-cyan-950/60 to-slate-950',
      'from-purple-950/60 to-slate-950',
      'from-rose-950/60 to-slate-950',
      'from-emerald-950/60 to-slate-950',
      'from-amber-950/60 to-slate-950'
    ];
    return gradients[id % gradients.length];
  };

  const getWatchStatusColor = (status: string) => {
    switch (status) {
      case 'WATCHED': return 'bg-cyber-green/10 border-cyber-green/30 text-cyber-green text-glow-green';
      case 'WATCHING': return 'bg-cyber-yellow/10 border-cyber-yellow/30 text-cyber-yellow';
      default: return 'bg-cyber-text/10 border-cyber-border text-cyber-text';
    }
  };

  // Cinematic 3D sliding rotations with page-flip direction tracking
  const triggerFlip = (dir: 'left' | 'right') => {
    setFlipDirection(dir);
    if (flipTimeoutRef.current) clearTimeout(flipTimeoutRef.current);
    flipTimeoutRef.current = setTimeout(() => setFlipDirection(null), 1300);
  };

  const slideLeft = () => {
    if (shuffledPool.length === 0) return;
    triggerFlip('left');
    setActiveIndex(prev => (prev - 1 + shuffledPool.length) % shuffledPool.length);
  };

  const slideRight = () => {
    if (shuffledPool.length === 0) return;
    triggerFlip('right');
    setActiveIndex(prev => (prev + 1) % shuffledPool.length);
  };

  const handleWheel = (e: React.WheelEvent) => {
    const now = Date.now();
    if (now - lastScrollTime.current < 250) return; // throttle scrolling speed for smooth flips
    lastScrollTime.current = now;
    if (e.deltaY > 0 || e.deltaX > 0) {
      slideRight();
    } else if (e.deltaY < 0 || e.deltaX < 0) {
      slideLeft();
    }
  };

  // Swiping/Dragging mouse and touch gesture handlers
  const handleMouseDown = (e: React.MouseEvent) => {
    if ((e.target as HTMLElement).closest('button, select, input, a')) return;
    isDragging.current = true;
    startX.current = e.clientX;
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging.current) return;
    const diff = e.clientX - startX.current;

    // Smooth panning drag detection threshold (80px)
    if (diff > 80) {
      slideLeft();
      startX.current = e.clientX;
    } else if (diff < -80) {
      slideRight();
      startX.current = e.clientX;
    }
  };

  const handleMouseUp = () => {
    isDragging.current = false;
  };

  const handleTouchStart = (e: React.TouchEvent) => {
    if ((e.target as HTMLElement).closest('button, select, input, a')) return;
    isDragging.current = true;
    startX.current = e.touches[0].clientX;
  };

  const handleTouchMove = (e: React.TouchEvent) => {
    if (!isDragging.current) return;
    const diff = e.touches[0].clientX - startX.current;
    if (diff > 60) {
      slideLeft();
      startX.current = e.touches[0].clientX;
    } else if (diff < -60) {
      slideRight();
      startX.current = e.touches[0].clientX;
    }
  };

  const handleTouchEnd = () => {
    isDragging.current = false;
  };

  // Generate 3D transform metrics based on responsive offset
  // ALL cards stay at rotateY(0deg) — NO card rotates in resting state.
  // The page-flip animation is handled by a one-shot CSS keyframe on the center card only.
  const getCardStyle = (offset: number) => {
    const width = windowWidth;
    const isLarge = width >= 1024;
    const isMedium = width >= 640;
    
    const baseTransform = 'translate3d(-50%, -50%, 0)';

    // Card 0 base width derived strictly from the card CSS class
    const W_b = isLarge ? 320 : isMedium ? 288 : 256;
    const card0Scale = 1.8;
    const card0Width = W_b * card0Scale;

    // Card ±1: center at left/right edge of card 0
    const tx_1 = 0.5 * card0Width;

    // Cards 2/3/4: evenly divide the distance from card 1's center to the screen edge.
    // Distance = (screenHalf - tx_1), divided into 4 equal segments.
    // Cards placed at 1/4, 2/4, 3/4 of that distance from card 1.
    const outerStep = (width / 2 - tx_1) / 4;
    const tx_2 = tx_1 + outerStep;
    const tx_3 = tx_1 + outerStep * 2;
    const tx_4 = tx_1 + outerStep * 3;
 
    // Cinematic slow fluid ease-out transition timing
    const transition = 'all 1250ms cubic-bezier(0.25, 1, 0.25, 1)';
 
    switch (offset) {
      case 0:
        return {
          zIndex: 40,
          opacity: 1,
          transform: `${baseTransform} translate3d(0, -5%, 0) scale(${card0Scale})`,
          filter: 'brightness(1) contrast(1)',
          transition,
          transformOrigin: 'center center',
        };
      case -1:
        return {
          zIndex: 30,
          opacity: 0.9,
          transform: `${baseTransform} translate3d(-${tx_1}px, -5%, 0) scale(${card0Scale * 0.95})`,
          filter: 'brightness(0.65) contrast(0.9)',
          transition,
          transformOrigin: 'center center',
        };
      case 1:
        return {
          zIndex: 30,
          opacity: 0.9,
          transform: `${baseTransform} translate3d(${tx_1}px, -5%, 0) scale(${card0Scale * 0.95})`,
          filter: 'brightness(0.65) contrast(0.9)',
          transition,
          transformOrigin: 'center center',
        };
      case -2:
        return {
          zIndex: 20,
          opacity: 0.75,
          transform: `${baseTransform} translate3d(-${tx_2}px, -5%, 0) scale(${card0Scale * 0.90})`,
          filter: 'brightness(0.45) contrast(0.8)',
          transition,
          transformOrigin: 'center center',
        };
      case 2:
        return {
          zIndex: 20,
          opacity: 0.75,
          transform: `${baseTransform} translate3d(${tx_2}px, -5%, 0) scale(${card0Scale * 0.90})`,
          filter: 'brightness(0.45) contrast(0.8)',
          transition,
          transformOrigin: 'center center',
        };
      case -3:
        return {
          zIndex: 10,
          opacity: 0.5,
          transform: `${baseTransform} translate3d(-${tx_3}px, -5%, 0) scale(${card0Scale * 0.85})`,
          filter: 'brightness(0.3) contrast(0.7)',
          transition,
          transformOrigin: 'center center',
        };
      case 3:
        return {
          zIndex: 10,
          opacity: 0.5,
          transform: `${baseTransform} translate3d(${tx_3}px, -5%, 0) scale(${card0Scale * 0.85})`,
          filter: 'brightness(0.3) contrast(0.7)',
          transition,
          transformOrigin: 'center center',
        };
      case -4:
        return {
          zIndex: 5,
          opacity: 0.4,
          transform: `${baseTransform} translate3d(-${tx_4}px, -5%, 0) scale(${card0Scale * 0.80})`,
          filter: 'brightness(0.2) contrast(0.6)',
          transition,
          transformOrigin: 'center center',
        };
      case 4:
        return {
          zIndex: 5,
          opacity: 0.4,
          transform: `${baseTransform} translate3d(${tx_4}px, -5%, 0) scale(${card0Scale * 0.80})`,
          filter: 'brightness(0.2) contrast(0.6)',
          transition,
          transformOrigin: 'center center',
        };
      default:
        return {
          zIndex: 0,
          opacity: 0,
          transform: `${baseTransform} translate3d(0, -5%, 0) scale(0.5)`,
          transition,
          transformOrigin: 'center center',
        };
    }
  };

  const activeItem = shuffledPool[activeIndex];

  return (
    <div className="h-screen w-full overflow-hidden select-none relative">
      {/* 3D Decrypt Vertical Spin injected styles */}
      <style>{`
        .style-3d {
          transform-style: preserve-3d;
          perspective: 1000px;
        }
        .backface-hidden {
          backface-visibility: hidden;
          -webkit-backface-visibility: hidden;
        }
      `}</style>

      {/* 1. CYBER DYNAMIC ISLAND SEARCH BAR (FLOATING ON TOP LEFT) */}
      <form
        onSubmit={handleSearchSubmit}
        onMouseEnter={() => setIsIslandFocused(true)}
        onMouseLeave={() => {
          setIsIslandFocused(false);
        }}
        className={`bg-black/95 border border-cyber-border flex flex-col items-center justify-between px-4 py-2 shadow-[0_0_30px_rgba(6,182,212,0.15)] absolute top-4 left-6 z-50 overflow-hidden origin-top-left ${islandFocused
            ? 'w-[90%] max-w-2xl h-[175px] rounded-2xl border-cyber-cyan/80 shadow-[0_0_40px_rgba(6,182,212,0.25)] py-4'
            : 'w-64 h-12 rounded-full py-2'
          }`}
        style={{
          transition: 'all 1250ms cubic-bezier(0.25, 1, 0.25, 1)'
        }}
      >
        {/* Collapsed Minimal State */}
        <div
          className="flex items-center justify-between w-full h-8 px-2 font-mono text-[10px] text-cyber-cyan tracking-widest cursor-pointer transition-all duration-300"
          style={{
            opacity: islandFocused ? 0 : 1,
            visibility: islandFocused ? 'hidden' : 'visible',
            height: islandFocused ? 0 : 'auto',
            overflow: 'hidden'
          }}
        >
          <span className="flex items-center gap-2">
            <span className={`w-1.5 h-1.5 rounded-full animate-ping ${searchText ? 'bg-cyber-yellow' : 'bg-cyber-cyan'}`}></span>
            <span className={searchText ? 'text-cyber-yellow' : ''}>
              {searchText ? 'RADAR LOCKED' : 'VAULT RADAR'}
            </span>
          </span>
          <Search className={`w-3.5 h-3.5 ${searchText ? 'text-cyber-yellow animate-pulse' : 'animate-pulse'}`} />
          <span className={searchText ? 'text-cyber-yellow' : ''}>
            {searchText ? 'FILTERED' : `${items.length} ACTIVE`}
          </span>
        </div>

        {/* Expanded Cyber Stage Controls */}
        <div
          className="w-full space-y-4 p-2 transition-all duration-500 ease-out"
          style={{
            opacity: expandedContentVisible ? 1 : 0,
            visibility: expandedContentVisible ? 'visible' : 'hidden',
            transform: expandedContentVisible ? 'translateY(0)' : 'translateY(6px)',
            display: islandFocused ? 'block' : 'none'
          }}
        >
          <div className="flex items-center gap-3">
            <Search className="w-4 h-4 text-cyber-cyan shrink-0" />
            <input
              type="text"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              placeholder="Scan movie titles, tags, or folder paths..."
              className="w-full bg-transparent border-none text-cyber-header text-sm placeholder-cyber-text/30 outline-none"
              autoFocus={islandFocused}
            />
          </div>

          {/* Multi-Parameter Filters */}
          <div className="grid grid-cols-2 gap-3 pt-3 border-t border-cyber-border/40 text-[10px] font-mono text-cyber-text">

            {/* Cabinet Drive Selector */}
            <div className="flex flex-col gap-1">
              <label className="text-[8px] font-bold text-cyber-cyan uppercase tracking-widest flex items-center gap-1">
                <HardDrive className="w-3 h-3 text-cyber-cyan" />
                CABINET DRIVE
              </label>
              <select
                value={selectedHdd}
                onChange={(e) => setSelectedHdd(e.target.value)}
                className="bg-cyber-bg border border-cyber-border rounded px-2 py-1 text-cyber-header outline-none cursor-pointer"
              >
                <option value="all">ALL DRIVES</option>
                {hdds.map(h => (
                  <option key={h.hdd_uuid} value={h.hdd_uuid}>{h.display_name.toUpperCase()}</option>
                ))}
              </select>
            </div>

            {/* Watch Status Selector */}
            <div className="flex flex-col gap-1">
              <label className="text-[8px] font-bold text-cyber-cyan uppercase tracking-widest flex items-center gap-1">
                <Eye className="w-3 h-3 text-cyber-cyan" />
                WATCH STATUS
              </label>
              <select
                value={watchFilter}
                onChange={(e) => setWatchFilter(e.target.value)}
                className="bg-cyber-bg border border-cyber-border rounded px-2 py-1 text-cyber-header outline-none cursor-pointer"
              >
                <option value="all">ALL STATUS</option>
                <option value="UNWATCHED">UNWATCHED</option>
                <option value="WATCHING">WATCHING</option>
                <option value="WATCHED">WATCHED</option>
              </select>
            </div>

            {/* Connection Toggles */}
            <div className="col-span-2 flex items-center justify-between mt-2 pt-2 border-t border-cyber-border/20">
              <label className="flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={activeOnly}
                  onChange={(e) => setActiveOnly(e.target.checked)}
                  className="rounded border-cyber-border bg-cyber-bg text-cyber-cyan focus:ring-0 focus:ring-offset-0"
                />
                Online Active Drives Only
              </label>

              <label className="flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={includeMissing}
                  onChange={(e) => setIncludeMissing(e.target.checked)}
                  className="rounded border-cyber-border bg-cyber-bg text-cyber-cyan focus:ring-0 focus:ring-offset-0"
                />
                Show Missing Artifacts
              </label>
            </div>
          </div>
        </div>
      </form>

      {/* 2. 3D FILMSTRIP CAROUSEL */}
      {isLoading ? (
        <div className="flex-1 flex flex-col items-center justify-center py-28 gap-4">
          <div className="w-12 h-12 border-4 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
          <p className="text-cyber-cyan text-xs font-mono tracking-widest uppercase">Initializing Cinematic Carousel...</p>
        </div>
      ) : shuffledPool.length === 0 ? (
        <div className="flex-1 border border-cyber-border bg-cyber-card/20 rounded-2xl p-16 text-center max-w-lg mx-auto space-y-4 my-10">
          <Film className="w-12 h-12 text-cyber-text/30 mx-auto" />
          <h3 className="text-base font-bold text-cyber-header font-mono">CABINET INACTIVE</h3>
          <p className="text-cyber-text text-xs max-w-xs mx-auto">
            Zero matching artifacts found under selected radar parameters. Refine island filters.
          </p>
        </div>
      ) : (
        <div className="absolute inset-0 w-full h-full flex flex-col items-center justify-center overflow-hidden z-10">

          {/* Main 3D Stage Ribbon */}
          <div
            className="relative w-full h-full flex items-center justify-center overflow-hidden perspective-1000 select-none cursor-grab active:cursor-grabbing"
            onWheel={handleWheel}
            onMouseDown={handleMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUp}
            onMouseLeave={handleMouseUp}
            onTouchStart={handleTouchStart}
            onTouchMove={handleTouchMove}
            onTouchEnd={handleTouchEnd}
          >
            {(() => {
              const poolLength = shuffledPool.length;
              // Prevent duplicate slots/keys when database has fewer than 9 items
              const maxSlots = Math.min(9, poolLength % 2 === 0 ? poolLength - 1 : poolLength);
              const half = Math.floor(maxSlots / 2);
              const offsets = [];
              for (let i = -half; i <= half; i++) {
                offsets.push(i);
              }
              return offsets;
            })().map((offset) => {
              const poolLength = shuffledPool.length;
              const index = (activeIndex + offset + poolLength) % poolLength;
              const item = shuffledPool[index];
              const isCenter = offset === 0;
              const bgGradient = getPosterGradient(item.id);

              return (
                <div
                  key={index}
                  onClick={() => {
                    if (offset !== 0) {
                      triggerFlip(offset > 0 ? 'right' : 'left');
                      setActiveIndex(index);
                    }
                  }}
                  onDragOver={(e) => {
                    if (isCenter) {
                      e.preventDefault();
                      setIsCenterDragOver(true);
                    }
                  }}
                  onDragLeave={() => {
                    if (isCenter) {
                      setIsCenterDragOver(false);
                    }
                  }}
                  onDrop={(e) => {
                    if (isCenter) {
                      e.preventDefault();
                      setIsCenterDragOver(false);
                      const file = e.dataTransfer.files?.[0];
                      if (file && file.type.startsWith('image/')) {
                        const reader = new FileReader();
                        reader.onloadend = () => {
                          uploadCoverBase64(reader.result as string, item.id);
                        };
                        reader.readAsDataURL(file);
                      }
                    }
                  }}
                  style={getCardStyle(offset)}
                  className={`absolute left-1/2 top-1/2 w-64 sm:w-72 lg:w-[320px] aspect-[2/3] cursor-pointer shadow-2xl style-3d ${isCenter
                      ? item.is_missing
                        ? 'shadow-[0_0_25px_rgba(239,68,68,0.35)]'
                        : 'shadow-[0_0_30px_rgba(6,182,212,0.45)]'
                      : ''
                    }`}
                >
                  <div
                    className="relative w-full h-full style-3d select-none"
                    style={isCenter && flipDirection ? {
                      animation: flipDirection === 'right'
                        ? 'pageFlipFromRight 1250ms cubic-bezier(0.25, 1, 0.25, 1) forwards'
                        : 'pageFlipFromLeft 1250ms cubic-bezier(0.25, 1, 0.25, 1) forwards',
                      transformOrigin: flipDirection === 'right' ? 'right center' : 'left center',
                    } : undefined}
                  >

                    {/* FRONT SIDE (Visible when Y-rotation is facing viewer) */}
                    <div
                      className="absolute inset-0 backface-hidden w-full h-full bg-cyber-card border rounded-2xl overflow-hidden flex flex-col justify-between p-0 z-10 transition-all duration-500 ease-out border-cyber-border/60 hover:border-cyber-cyan/35 style-3d select-none"
                      style={{
                        borderColor: isCenter
                          ? item.is_missing ? '#ef4444' : '#06b6d4'
                          : undefined,
                        boxShadow: isCenter && !item.is_missing ? '0 0 15px rgba(6,182,212,0.3)' : undefined
                      }}
                    >
                      {/* Center Card Direct Drag-and-Drop HUD Overlay */}
                      {isCenter && isCenterDragOver && (
                        <div className="absolute inset-0 bg-cyber-cyan/35 backdrop-blur-[2px] border-2 border-cyber-cyan z-50 flex flex-col items-center justify-center p-3 text-center">
                          <Upload className="w-8 h-8 text-cyber-cyan animate-bounce" />
                          <span className="text-[9px] font-mono text-cyber-cyan font-bold tracking-widest mt-1">
                            DROP IMAGE HERE
                          </span>
                        </div>
                      )}

                      {item.cover_url ? (
                        <img
                          src={item.cover_url}
                          alt={item.name}
                          className="w-full h-full object-cover"
                          loading="lazy"
                        />
                      ) : (
                        <div className={`absolute inset-0 bg-gradient-to-b ${bgGradient} p-5 flex flex-col justify-between`}>
                          <div className="flex items-center justify-between">
                            <span className={`px-2 py-0.5 border text-[8px] font-extrabold rounded uppercase tracking-wider ${getWatchStatusColor(item.watch_status)}`}>
                              {item.watch_status}
                            </span>
                          </div>

                          <div className="text-center select-none py-4 my-auto">
                            <span className="text-5xl font-extrabold text-cyber-text/25 tracking-wider font-mono">
                              {item.name.substring(0, 2).toUpperCase()}
                            </span>
                          </div>

                          <div className="flex items-center gap-1">
                            {item.rating ? (
                              <div className="flex items-center gap-0.5 bg-black/60 px-1.5 py-0.5 rounded text-[9px] text-cyber-yellow font-bold border border-cyber-yellow/20">
                                <Star className="w-2.5 h-2.5 fill-cyber-yellow text-cyber-yellow" />
                                <span>{item.rating}</span>
                              </div>
                            ) : (
                              <span className="text-[9px] text-cyber-text/40 font-mono">UNRATED</span>
                            )}
                          </div>
                        </div>
                      )}

                      {/* Disconnected Layer Tag */}
                      {!!item.is_missing && (
                        <div className="absolute inset-0 bg-red-950/45 backdrop-blur-[2px] flex items-center justify-center p-3">
                          <span className="px-3 py-1 bg-red-950/90 border border-red-500 text-red-400 font-mono text-[9px] font-extrabold rounded-md shadow-2xl tracking-wider animate-pulse">
                            DISCONNECTED
                          </span>
                        </div>
                      )}

                      {/* Shadow overlay under cover */}
                      <div className="absolute inset-0 bg-gradient-to-t from-black via-transparent to-transparent opacity-80" />
                    </div>

                    {/* BACK SIDE (Visible when Y-rotation is flipped 180deg) */}
                    <div
                      className="absolute inset-0 backface-hidden w-full h-full bg-gradient-to-br from-cyber-bg to-cyber-card border border-cyber-border/80 rounded-2xl p-4 flex flex-col justify-between [transform:rotateY(180deg)] select-none"
                    >
                      <div className="w-full h-full border border-cyber-cyan/15 rounded-xl bg-black/55 flex flex-col items-center justify-center relative overflow-hidden">
                        {/* Glowing emblem */}
                        <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(6,182,212,0.08),transparent)] animate-pulse" />

                        <div className="relative z-10 flex flex-col items-center justify-center text-center p-2">
                          <Film className="w-8 h-8 text-cyber-cyan/40 animate-pulse mb-2" />
                          <span className="text-[8px] font-mono text-cyber-cyan/50 tracking-[0.25em] font-extrabold block">
                            MOVIE VAULT
                          </span>
                          <span className="text-[6px] font-mono text-cyber-text/30 uppercase mt-1.5 tracking-widest block max-w-full truncate">
                            {item.name.substring(0, 15).toUpperCase()}
                          </span>
                        </div>
                      </div>
                    </div>

                  </div>
                </div>
              );
            })}
          </div>

          {/* Carousel Absolute Buttons */}
          <button
            onClick={slideLeft}
            className="absolute left-4 lg:left-12 p-3 bg-cyber-card/70 border border-cyber-border hover:border-cyber-cyan/50 hover:text-cyber-cyan rounded-full transition-all text-cyber-text z-30"
          >
            <ChevronLeft className="w-6 h-6" />
          </button>

          <button
            onClick={slideRight}
            className="absolute right-4 lg:right-12 p-3 bg-cyber-card/70 border border-cyber-border hover:border-cyber-cyan/50 hover:text-cyber-cyan rounded-full transition-all text-cyber-text z-30"
          >
            <ChevronRight className="w-6 h-6" />
          </button>

          {/* Carousel Dot Track (Absolute floating capsule right above the Details Panel) */}
          <div className="absolute bottom-[225px] left-1/2 -translate-x-1/2 flex items-center gap-1.5 font-mono text-[9px] text-cyber-text/40 select-none bg-black/60 border border-cyber-border/40 px-3 py-1 rounded-full z-30">
            <span>INDEX</span>
            <strong className="text-cyber-cyan font-bold">{activeIndex + 1}</strong>
            <span>OF</span>
            <strong>{shuffledPool.length}</strong>
          </div>
        </div>
      )}

      {/* 3. CINEMATIC DETAILS PANEL AT BASE (WIDESCREEN 3-COLUMN LAYOUT) */}
      {activeItem && !isLoading && (
        <div
          className="absolute bottom-2 left-1/2 -translate-x-1/2 w-[96%] bg-cyber-card/35 backdrop-blur-xl border border-cyber-border/70 rounded-2xl p-4 flex flex-row gap-6 justify-between items-stretch h-[210px] z-30 shadow-[0_-20px_50px_rgba(0,0,0,0.85)]"
        >
          {/* COLUMN 1: IDENTIFICATION & METADATA (Left Side) */}
          <div className="w-1/3 flex flex-col justify-between border-r border-cyber-border/40 pr-6">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className={`px-2 py-0.5 border text-[9px] font-extrabold rounded uppercase tracking-wider ${getWatchStatusColor(activeItem.watch_status)}`}>
                  {activeItem.watch_status}
                </span>
                <span className="px-2.5 py-0.5 bg-cyber-cyan/10 border border-cyber-cyan/20 text-cyber-cyan text-[9px] font-mono rounded">
                  {activeItem.hdd_display_name?.toUpperCase() || "EXTERNAL MOUNT"}
                </span>
              </div>

              <h2 className="text-base lg:text-lg font-extrabold text-cyber-header tracking-wide line-clamp-2 text-glow-cyan" title={activeItem.name}>
                {activeItem.name}
              </h2>
            </div>

            <div className="space-y-2">
              {/* Relative path view */}
              <div className="bg-black/45 border border-cyber-border/60 rounded-lg p-2 text-[10px] font-mono text-cyber-header truncate" title={activeItem.relative_path}>
                <span className="text-cyber-text/50 mr-1.5 font-bold">PATH:</span>
                {activeItem.relative_path}
              </div>

              {/* Date metadata */}
              <div className="flex items-center gap-1.5 text-[9px] font-mono text-cyber-text/60">
                <Calendar className="w-3 h-3 text-cyber-cyan shrink-0" />
                <span>ARCHIVE DATE:</span>
                <strong className="text-cyber-header font-bold">
                  {activeItem.created_at ? new Date(activeItem.created_at).toLocaleDateString() : 'UNKNOWN'}
                </strong>
              </div>
            </div>
          </div>

          {/* COLUMN 2: CUSTOM COVER BINDER (Center Stage) */}
          <div className="w-1/3 flex flex-col justify-between border-r border-cyber-border/40 px-6">
            {/* Local File Upload Trigger */}
            <div className="relative">
              <button
                type="button"
                className="w-full flex items-center justify-center gap-2 px-3 py-1.5 border border-cyber-text/30 text-cyber-text bg-cyber-bg/20 hover:border-cyber-cyan/50 hover:text-cyber-cyan rounded-lg text-[10px] font-bold font-mono transition-all uppercase tracking-wider cursor-pointer"
              >
                {isUploadingCover ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin text-cyber-cyan" />
                ) : (
                  <Upload className="w-3.5 h-3.5 shrink-0" />
                )}
                {isUploadingCover ? "UPLOADING COVER..." : "UPLOAD LOCAL COVER"}
              </button>
              <input
                type="file"
                accept="image/*"
                onChange={(e) => handleFileUpload(e, activeItem.id)}
                className="absolute inset-0 opacity-0 cursor-pointer"
                disabled={isUploadingCover}
              />
            </div>

            {/* URL Cover Input Box */}
            <div className="p-2.5 bg-black/40 border border-cyber-border/50 rounded-xl space-y-1.5">
              <span className="block text-[8px] font-mono font-bold tracking-widest text-cyber-text/50 uppercase">BIND COVER LINK</span>
              <div className="flex gap-2">
                <input
                  type="url"
                  value={coverUrlInput}
                  onChange={(e) => setCoverUrlInput(e.target.value)}
                  placeholder="https://image-host.com/anime.jpg"
                  className="flex-1 bg-cyber-bg border border-cyber-border focus:border-cyber-cyan rounded-md px-2 py-0.5 text-[9px] text-cyber-header outline-none font-mono"
                />
                <button
                  type="button"
                  onClick={() => handleUrlUpload(activeItem.id)}
                  className="p-1 bg-cyber-cyan text-black rounded hover:bg-cyber-cyan/85 transition-colors shrink-0"
                >
                  {isUploadingCover ? <Loader2 className="w-3 h-3 animate-spin" /> : <Link className="w-3 h-3" />}
                </button>
              </div>
            </div>

            {/* Drop helper text */}
            <span className="block text-[8px] font-mono text-cyber-text/30 uppercase text-center">
              * Drag-and-drop cover directly onto active card above
            </span>
          </div>

          {/* COLUMN 3: RATINGS & CABINET CONTROL (Right Side) */}
          <div className="w-1/3 flex flex-col justify-between pl-6">
            {/* Watch Status Modifier Grid */}
            <div className="space-y-1">
              <span className="block text-[8px] font-mono font-bold tracking-widest text-cyber-cyan uppercase">WATCH STATUS MODIFIER</span>
              <div className="grid grid-cols-3 gap-1">
                {['UNWATCHED', 'WATCHING', 'WATCHED'].map(status => (
                  <button
                    key={status}
                    onClick={() => handleUpdateWatchStatus(activeItem, status)}
                    className={`py-1 text-[8px] font-mono font-bold tracking-wider rounded border transition-all ${activeItem.watch_status === status
                        ? 'bg-cyber-cyan border-cyber-cyan text-black shadow-lg shadow-cyber-cyan/10'
                        : 'bg-cyber-bg/40 border-cyber-border text-cyber-text hover:border-cyber-text/40'
                      }`}
                  >
                    {status}
                  </button>
                ))}
              </div>
            </div>

            {/* Star Rating modifiers */}
            <div className="space-y-1">
              <span className="block text-[8px] font-mono font-bold tracking-widest text-cyber-yellow uppercase">ASSIGN STARS</span>
              <div className="flex items-center gap-1">
                {[1, 2, 3, 4, 5].map(stars => (
                  <button
                    key={stars}
                    onClick={() => handleUpdateRating(activeItem, stars)}
                    className={`p-1 rounded border transition-all ${activeItem.rating && activeItem.rating >= stars
                        ? 'bg-cyber-yellow/15 border-cyber-yellow text-cyber-yellow shadow-lg shadow-cyber-yellow/10'
                        : 'bg-cyber-bg/40 border-cyber-border text-cyber-text/30 hover:border-cyber-text/60'
                      }`}
                  >
                    <Star className={`w-3.5 h-3.5 ${activeItem.rating && activeItem.rating >= stars ? 'fill-cyber-yellow' : ''}`} />
                  </button>
                ))}
                {activeItem.rating && (
                  <button
                    onClick={() => handleUpdateRating(activeItem, null)}
                    className="ml-auto text-[8px] font-mono text-red-400 hover:underline animate-pulse"
                  >
                    CLEAR
                  </button>
                )}
              </div>
            </div>

            {/* Folder Launcher trigger */}
            <button
              onClick={() => handleOpenFolder(activeItem)}
              className="w-full flex items-center justify-center gap-2 px-3 py-1.5 border border-cyber-cyan/40 text-cyber-cyan bg-cyber-cyan/5 hover:bg-cyber-cyan/15 rounded-lg text-[10px] font-bold font-mono transition-all uppercase tracking-wider"
            >
              <FolderOpen className="w-3.5 h-3.5 shrink-0" />
              EXPLORE MOVIE DIRECTORY
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
