```text
    _    _   _ ___ __  __ _____  __     __ _   _ _   _ _____ 
   / \  | \ | |_ _|  \/  | ____| \ \   / // \ | | | | |_   _|
  / _ \ |  \| || || |\/| |  _|    \ \ / // _ \| | | |   | |  
 / ___ \| |\  || || |  | | |___    \ V // ___ \ |_| |   | |  
/_/   \_\_| \_|___|_|  |_|_____|    \_//_/   \_\___/    |_|  
                                                             
        - THE ULTIMATE OTACRYPT MEDIA VAULT ARCHITECT v2.0 -
```

> **"2D > 3D! Dù cho thế giới ngoài kia có sụp đổ, kho báu Anime của ta vẫn sẽ trường tồn trên các ổ cứng gắn ngoài!"** 🌸

---

[![Tauri v2](https://img.shields.io/badge/Tauri-v2--beta-blue?style=for-the-badge&logo=tauri&logoColor=white&color=FF5722)](https://tauri.app/)
[![Vite](https://img.shields.io/badge/Vite-5.x-blue?style=for-the-badge&logo=vite&logoColor=white&color=9C27B0)](https://vitejs.dev/)
[![React](https://img.shields.io/badge/React-18.x-blue?style=for-the-badge&logo=react&logoColor=white&color=00BCD4)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Latest-green?style=for-the-badge&logo=fastapi&logoColor=white&color=4CAF50)](https://fastapi.tiangolo.com/)
[![Rust](https://img.shields.io/badge/Rust-Inside-orange?style=for-the-badge&logo=rust&logoColor=white&color=795548)](https://www.rust-lang.org/)
[![Python](https://img.shields.io/badge/Python-3.10+-blue?style=for-the-badge&logo=python&logoColor=white&color=3F51B5)](https://www.python.org/)

---

## 🌸 1. PHÁP BẢO TỐI THƯỢNG CỦA HỘI HIKIKOMORI (TỔNG QUAN)

Hỡi các đồng đạo **Wibu Công Nghệ (Tech Otaku)**! Bạn có đang sở hữu một gia tài đồ sộ gồm hàng chục Terabyte Anime chất lượng cao (Bluray, Remux, Uncensored, Hent... *khụ khụ*... Anime học đường) phân tán rải rác trên hàng tá chiếc ổ cứng di động cắm ngoài? 

Bạn mệt mỏi vì cảnh:
* 😭 Rút ra cắm vào 5 cái ổ cứng chỉ để tìm xem tập phim Waifu yêu thích nằm ở xó nào.
* 💀 Bị "ngập lụt" trong hàng trăm bộ Anime thuộc list **"Plan to Watch"** nhưng tối nào cũng mất 2 tiếng lướt danh sách chỉ để... tắt máy đi ngủ vì không biết chọn bộ nào.
* 🐌 Sử dụng các phần mềm Media Server (Plex, Jellyfin) thì quá nặng nề, tốn tài nguyên máy tính một cách vô lý cho một ứng dụng desktop.

**ANIME VAULT** chính là thần khí cứu rỗi linh hồn bạn! Được kế thừa và nâng cấp toàn diện từ phiên bản PyQt6 cổ lỗ sĩ, phiên bản **Tauri v2 + Vite + React + FastAPI** này mang lại tốc độ duyệt phim nhanh như tốc độ dịch chuyển tức thời của Goku, đi kèm giao diện mang hơi thở Cyberpunk đầy ma mị!

---

## 🔮 2. MA PHÁP CẤU TRÚC: RUST HỘ THỂ - PYTHON TRIỆU HỒI - WEB HIỂN THỊ

Không thèm chơi với mấy thứ Electron ngốn RAM như Chrome, ứng dụng của chúng ta sử dụng bí thuật kết hợp của 3 thế giới:

```mermaid
graph TD
    A[WebView - React/TS/Vite/Tailwind] <-->|Triệu hồi ma pháp API / Port 5000| B[Python Backend - FastAPI]
    C[Tauri Core - Rust] -->|Tự động thức tỉnh tiến trình ngầm| B
    C <-->|Lớp bảo hộ WebView & Xử lý Window Event| A
    B <-->|Truy xuất dữ liệu siêu tốc| D[(SQLite Database)]
    B <-->|Đọc/Ghi dữ liệu & Cất giấu Cover| E[Các ổ cứng chứa đầy Waifu - External HDDs]
    C -->|Đóng phong ấn App| F[Kill sạch tiến trình Python ngầm]
```

* **Rust (Lớp vỏ hộ vệ Tauri v2):** Trọng lượng siêu nhẹ, bảo vệ tài nguyên RAM của bạn. Khi ứng dụng thức tỉnh, Rust sẽ âm thầm triệu hồi Server Python FastAPI ở chế độ ẩn danh hoàn toàn (CREATE_NO_WINDOW trên Windows). Khi bạn đóng App, Rust sẽ tự động thi triển sát chiêu tiêu diệt tiến trình Python ngầm, không để lại bất kỳ dấu vết nào trong Task Manager.
* **Python (Linh hồn FastAPI Backend):** Sử dụng các ma pháp mạnh mẽ nhất của Python để tương tác trực tiếp với ổ cứng, quét file đệ quy cực nhanh, cấu trúc SQLite nhẹ nhàng nhưng chứa được cả vũ trụ Anime.
* **React + Vite (Nhãn thuật Frontend):** Mang đến giao diện đắm chìm, mượt mà ở tần số quét cao, tương tác mượt mà như việc xoa đầu các bé Loli/Waifu trong game 2D!

---

## ⚔️ 3. THẬP ĐẠI THẦN THÔNG (TÍNH NĂNG CHÍNH)

### 🔌 A. Dynamic Multi-HDD Auto-Scanner (Huyết Kế Giới Hạn Quét Đa Ổ Cứng)
* Tự động ghim một tệp định danh ẩn `.vault_id` (UUID siêu mã hóa) vào mỗi ổ cứng di động của bạn khi đăng ký.
* Nhận diện thông minh trạng thái `Online / Offline` của từng ổ cứng. Ổ cứng đã rút ra? Bạn vẫn thoải mái ngắm nghía, tìm kiếm danh sách Anime của ổ đó trong thư viện như một bóng ma dữ liệu!

### 🖼️ B. Self-Contained Portable Cover Art (Cất Giấu Ảnh Waifu Vào Ổ Cứng)
* Khi bạn tải lên ảnh bìa (Cover Image) cho Anime yêu thích qua giao diện, hệ thống sẽ tự động chuyển mã Base64 và ghi thẳng file `cover.jpg` **vào ngay bên trong thư mục chứa bộ phim đó trên ổ cứng**.
* Giúp dữ liệu phim luôn đi kèm ảnh bìa nguyên vẹn. Cho dù bạn cắm ổ cứng sang máy tính khác, Waifu của bạn vẫn có hình ảnh đầy đủ, không bao giờ bị lạc mất!

### 🎲 C. Ultimate Gacha Picker (Vòng Quay Cứu Rỗi Otaku)
* Hội chứng "Khó chọn phim" của bạn sẽ bị tiêu diệt hoàn toàn bởi tính năng **Gacha Randomizer**.
* Đặt bộ lọc siêu chi tiết: chọn ngẫu nhiên theo Tag (Ví dụ: *Isekai, Ecchi, Romance*), điểm số tối thiểu, hoặc lọc theo trạng thái cày phim (`Plan to Watch`, `Watching`, `Watched`).
* **Thuật toán kháng lặp:** Tự động loại trừ $N$ bộ phim đã xem/quay trúng gần đây để vòng quay gacha luôn mang lại trải nghiệm tươi mới và hồi hộp!

### 📂 D. Thần thông một chạm Explorer
* Một cú click chuột nhẹ nhàng từ giao diện sẽ mở ngay thư mục chứa phim tương ứng trong Windows Explorer. Rất tiện lợi để bạn copy, chỉnh sửa hay cắm sub rời.

---

## 📜 4. NGHI THỨC TRIỆU HỒI DỰ ÁN (SETUP)

### Các nguyên liệu cần có sẵn trong máy pháp sư:
* **Node.js** (Phiên bản ổn định mới nhất)
* **Python 3.10+** (Nhớ tích chọn "Add Python to PATH" lúc cài, không là ma pháp thất bại đó!)
* **Rust & Cargo** (Đọc tài liệu cài đặt của Tauri)

### Các bước thực hiện nghi thức:

1. **Triệu hồi mã nguồn từ hư không:**
   ```bash
   git clone https://github.com/YOUR_USERNAME/media-vault.git
   cd media-vault
   ```

2. **Truyền nội lực cho Backend Python:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Cài đặt kết giới Frontend:**
   ```bash
   cd frontend
   npm install
   cd ..
   ```

4. **Kích hoạt ma trận ở chế độ nhà phát triển (Dev Mode):**
   Chỉ một câu thần chú duy nhất, toàn bộ hệ thống Tauri, Frontend React và Backend FastAPI Python sẽ đồng loạt thức tỉnh:
   ```bash
   npm run tauri dev
   ```

---

## 📂 BẢN ĐỒ CẤU TRÚC PHÂN CỰC
```text
Media_vault/
├── movie_vault/           # Linh hồn Python Backend (FastAPI & Core)
│   ├── core/              # Bí kíp xử lý SQLite DB, Quét HDD, Thuật toán Gacha
│   ├── data/              # Trái tim SQLite (Lưu trữ thông tin Waifu & Backups)
│   └── server.py          # Cổng API FastAPI thần thánh (Cổng 5000)
├── frontend/              # Giao diện hiển thị React + Vite + CSS
│   ├── src/               # Các ảo ảnh hiển thị (Dashboard, Library, RandomPicker...)
│   └── package.json       # Trình quản lý kết giới thư viện NPM
├── src-tauri/             # Hộ vệ Rust (Tauri v2)
│   ├── src/               # Code Rust kiểm soát, thu phục tiến trình Python ngầm
│   └── tauri.conf.json    # Khế ước cấu hình tối cao của Tauri
├── requirements.txt       # Danh sách dược liệu Python cần nạp
└── .gitignore             # Trận pháp loại bỏ uế thổ (Bỏ qua HDD test, build rác)
```

---

## 🔮 5. CON ĐƯỜNG ĐẮC ĐẠO CỦA WIBU VƯƠNG (ROADMAP)
* [ ] 🎬 **Trình chiếu tối thượng (Local Streaming):** Hỗ trợ phát video trực tiếp chất lượng cao (MKV/MP4 kèm Subtitle) từ HDD cắm ngoài thẳng lên cửa sổ Tauri thông qua giao thức Stream API của FastAPI.
* [ ] 📝 **Cào thông tin tự động (Auto-cào MAL/Anilist):** Nhận diện tên thư mục Anime, tự động lên các thánh địa MyAnimeList/Anilist để cào điểm số, mô tả, ảnh nền và diễn viên lồng tiếng (Seiyuu) về lưu vào DB.
* [ ] 🎨 **Hệ thống skin lộng lẫy:** Bổ sung giao diện mang chủ đề Neon Eva-01 (Tím/Xanh lá), Sakura Lofi (Hồng nhẹ nhàng ấm áp) và Cyberpunk Red.

---

## 🤝 HỘI PHÁP SƯ ĐÓNG GÓP (CONTRIBUTIONS)
Mọi ý kiến đóng góp, báo lỗi (Bug Report) hoặc đề xuất các tính năng wibu điên rồ khác luôn được chào đón nhiệt liệt từ các đạo hữu! Đừng ngần ngại mở một **Issue** hoặc gửi một **Pull Request** để cùng nhau hoàn thiện hệ sinh thái quản lý Waifu tối thượng này!

> *"Thế giới ảo này có thể là giả, nhưng tình yêu của chúng ta dành cho Waifu là thật. Hãy cùng nhau xây dựng một thánh đường Anime trường tồn!"* 🌸

---
**Developed with 💖 by a Tech Otaku.**  
*Chúc các đạo hữu có những đêm cày Anime cực kỳ thăng hoa và trọn vẹn! Banzai!*
