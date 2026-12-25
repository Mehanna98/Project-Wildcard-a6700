# Changelog — Project Wildcard a6700

All notable changes to **Project Wildcard a6700** (Zero-Flash USB/Android + **WildPilot** SD Auto-Boot) are documented here in plain English.

---

## v2.0.0 (2026-12-25) — Trust Fixes, One-Tap Presets & WildPilot v2.0 (`Fn` Menu)

### Major Bug Fixes
- **Fixed Open Gate Hot-Pixel Mapping (#7):** Every Sony a6700 has its own factory sensor hot-pixel map, which Sony normally crops to 16:9 for video. Project Wildcard now dynamically reads *your* camera's full-sensor hot-pixel map, repacks it for the taller 3:2 Open Gate frame when turning Open Gate ON, and restores the stock map cleanly when turning Open Gate OFF (in both Zero-Flash and WildPilot).
- **Fixed Creative Look "Restore to Stock" Completeness (#12 / PR #13):** Previously, restoring Creative Looks zeroed out 28 factory bytes inside Sony's last two Chroma slots (slots 28 & 29), which could leave the camera's saved settings cache in an in-between state after shutdown. Stock restore (in `a6700_cc_restore_stock.so`, `Wild Looks`, `Fuji`, and `WildPilot`) now restores those exact 28 factory bytes — leaving unit 0 100% byte-identical to factory stock and automatically healing cameras previously affected.
- **Added S&Q / Time-Lapse Auto-Guard (#8):** Turning the physical mode dial to **S&Q** or **Time-Lapse** while 4K Open Gate (3:2) is enabled now automatically and safely reverts Open Gate before S&Q starts, preventing black-screen freezes and RAM resets. Turning Open Gate ON while already in S&Q shows `Exit S&Q` safely.

### Everyday Quality-of-Life Upgrades
- **One-Tap Startup Presets & In-App Menu Guide (#6):**
  - **Android App (v2.4.0):** Added saved **Startup Preset** checkboxes (*Power-Off Shutter*, *SD Speed Bypass*, *Cine EI / Quick*, *De-Squeeze 1.3x*, and *Default Look Pack: Stock / FL2-3 / Fuji*) auto-applied in one USB session, plus a built-in **Menu Guide** button and guided **Remove / Stock** dialog.
  - **Desktop Loader (Windows & macOS):** Added `[P]` **Configure Saved Startup Preset**, `[L]` **1-Tap Load Saved Preset**, and `[H]` **Camera Menu Guide & Safe Removal Help** (`--preset`, `--load-preset`, `--guide`).
- **WildPilot v2.0 — Smooth Video-Mode Boot, Auto-Remember Open Gate & Native Sony `Fn` Menu:**
  - **No More "Boot Stills" Hassle:** Turning Open Gate ON while already in Video mode automatically performs a quick ~1s Video → Playback → expand → Video bounce behind the scenes so you never have to touch Photo mode.
  - **Survives Power-Off & Battery Swaps:** Saves your Open Gate toggle (`og=1` / `og=0`) to `pilot/modules/pilot_wildcard_menu/config.txt` on your SD card, so leaving Open Gate ON automatically boots right back into Open Gate on every power-on!
  - **Standalone (default 2 files):** Zero extra plugins — boots Sony's native **Wild Shooting**, **Wild Looks**, and **Wild Setup** menus automatically from your SD card.
  - **With Pilot `MenuUI v0.6.0`:** Automatically detects `pilot_menu_ui.so` with zero menu conflict and exposes **4K Open Gate (3:2)**, **Wild Looks**, and **De-Squeeze (1.3x)** directly to Sony's native **`Fn` quick menu** (`Setup → Operation Customize → Fn Menu Settings`), while staying compatible with Pilot modules like **Comp Photo**.
- **Detailed Release Changelog (#5):** Added this `CHANGELOG.md` so every release clearly lists what changed.

---

## v1.4.0 — WildPilot Auto-Boot, Leica 8-Sim Pack & 5GHz Wi-Fi
- Added **WildPilot** SD-card auto-boot modules (`wildpilot/`).
- Added **Leica 8-Sim** Creative Look pack alongside **Stock**, **FL2 / FL3**, and **Fujifilm 8-Sim**, with 16 built-in on-camera `Rec WB:` notes.
- Added **Worldwide 5GHz Wi-Fi** toggle and reorganized menus into **Wild Shooting**, **Wild Looks**, and **Wild Setup**.

## v1.1.0 — Hardware 1.3x De-Squeeze & Independent 3:2 Playback Toggle
- Added real-time hardware **1.3x Anamorphic De-Squeeze (`2.31:1`)** across LCD, EVF, and HDMI with synced AF boxes.
- Added independent **3:2 Playback Fix** toggle and Android USB-OTG APK loader.

## v1.0.1 — Fuji v4.1 Full 10-Bit Highlight Fix
- Moved Acros (`BW`) and Movie Astia (`PT`) off Sony Picture Profile slots (`20..36`), restoring full 10-bit `1023/1023` highlight latitude.

## v1.0.0 — Initial Zero-Flash Release
- Initial RAM-only release for Sony ILCE-6700 FW v2.00: 4K 3:2 Open Gate, Cine EI / Quick, SD Speed Bypass, Power-Off Shutter, and Creative Looks.
