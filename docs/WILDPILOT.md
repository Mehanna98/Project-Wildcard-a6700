# WildPilot v2.0 Setup Guide (Auto-Boot from SD Card + Optional Native `Fn` Menu)

**WildPilot v2.0** brings **Project Wildcard** (**Wild Shooting**, **Wild Looks**, and **Wild Setup**) to your Sony **ILCE-6700 (FW v2.00)** automatically on every power-on and battery swap — **with zero USB cable**, **dynamic Open Gate hot-pixel fixing**, **S&Q auto-guard**, **100% factory-exact Creative Look restore**, and **optional Sony native `Fn` quick-menu support**!

---

## How WildPilot Works (In Plain English)

Instead of plugging in a phone or PC after every battery change:

1. **One-time AP-only loader install (via official [Pilot Manager](https://github.com/Himpq/Pilot)):** Adds a tiny startup loader (`pilot.so`) to your camera's Linux side so it looks for a `pilot/` folder on your SD card when the camera boots.
   - **No sensor-chip (`UIPC v4`) flash is required!** Only the AP-only loader is used — your camera's sensor processor stays 100% factory stock.
   - **Built-in boot-loop safety fuse:** Pilot automatically checks a safety fuse on the SD card during boot. If a module ever fails to load cleanly, Pilot quarantines it on the next boot so the camera stays safe and bootable.
2. **Pure Project Wildcard SD modules (`wildpilot/pilot/`):** Your SD card contains **only** two tiny Wildcard files (`pilot_wildcard_looks.so` and `pilot_wildcard_menu.so`) plus `modules.json`.
   - **100% reversible in seconds:** Remove `pilot/modules.json` (or insert a fresh SD card without a `pilot/` folder) and your camera boots completely stock with zero menus modified.
   - **Zero flash writes by WildPilot modules:** Both WildPilot modules run strictly in RAM — Project Wildcard **never** includes or redistributes any flash-writing binaries.

> **Important Note:** While WildPilot's own modules never write to flash, Step 1 uses the external open-source **[Pilot Manager](https://github.com/Himpq/Pilot)** to install Pilot's one-time AP-only bootloader. If you prefer **zero firmware modifications of any kind**, use the standard **Zero-Flash (USB / Android)** mode in the main [README](../README.md) instead!

---

## What You Get Automatically on Every Boot

Every **Project Wildcard v2.0** feature boots silently in the background (~1 second after power-on):

- **`Shooting → Shooting Mode → Wild Shooting`**
  - **4K Open Gate (3:2)** *(3840×2560, 24p NTSC / 25p & 50p PAL, auto frame-rate guard, **per-camera dynamic hot-pixel map fix**, and **automatic S&Q / Time-Lapse crash guard**)*
  - **3:2 Playback Fix** *(independent on/off toggle)*
  - **De-Squeeze (1.3x)** *(LCD, EVF, HDMI + synced AF boxes)*
  - **Cine EI / Quick** *(dual Base ISO 800 / 2500 + LUT monitoring)*
- **`Exposure/Color → Color/Tone → Wild Looks`**
  - **Creative Look Pack** (`Stock`, `FL2 / FL3`, `Fujifilm`, `Leica` — live native menu renaming + 16 built-in `Rec WB:` on-camera notes + 100% byte-exact factory Stock restore)
- **`Setup → Operation Customize → Wild Setup`**
  - **SD Speed Bypass**
  - **Power-Off Shutter**
  - **5GHz Wi-Fi**

---

## Two Ways to Run WildPilot v2.0

### Mode A — Standalone WildPilot *(Default — Only 2 Files, Zero Extra Plugins)*
Use the exact `wildpilot/pilot/` folder as-is (`pilot_wildcard_looks.so` + `pilot_wildcard_menu.so` + `modules.json`). You get Sony's native **Wild Shooting**, **Wild Looks**, and **Wild Setup** menus with zero extra Pilot menus.

### Mode B — Native Sony `Fn` Menu Mode *(Optional — Works with Pilot `MenuUI v0.6.0`)*
Want **4K Open Gate (3:2)**, **Wild Looks**, and **De-Squeeze (1.3x)** right inside Sony's built-in **`Fn` quick menu** (or want to run Pilot modules like **Comp Photo** Live ND / Multi-Exposure alongside Wildcard)?
1. Download official `pilot_menu_ui.so` (**MenuUI v0.6.0+**) from **[Himpq/Pilot Releases](https://github.com/Himpq/Pilot/releases)** and drop it into `<SD Card>/pilot/`.
2. List `pilot_menu_ui.so` **first** in `pilot/modules.json`:
   ```json
   {
     "modules": [
       "pilot_menu_ui.so",
       "pilot_wildcard_looks.so",
       "pilot_wildcard_menu.so"
     ]
   }
   ```
3. WildPilot automatically detects `MenuUI v0.6.0` with **zero menu conflict** and registers **4K Open Gate (3:2)**, **Wild Looks**, and **De-Squeeze (1.3x)** for Sony's native **`Fn` Menu Settings** (`Setup → Operation Customize → Fn Menu Settings`)!

---

## Step-by-Step Installation

### Step 1 — One-Time Pilot AP-Only Setup (External Official Tool)
1. Confirm your camera is a **Sony ILCE-6700 running Firmware v2.00** (`Menu → Setup → Setup Option → Version`).
2. Before flashing, turn **Power-Off Shutter** OFF if you previously enabled it (`Setup → Setup Option → Anti-dust Function → Shutter When Pwr OFF → Off`), make sure your battery is **> 50%**, and put the mode dial on **Photo / Stills** (M/A/S/P).
3. Download the official **Pilot Manager** from **[Himpq/Pilot Releases](https://github.com/Himpq/Pilot/releases)**.
4. Follow Pilot Manager's built-in **AP Patch** tab:
   - Click **1. Verify** first (read-only safety check).
   - Once verified green, click **2. Flash** (takes ~20 seconds — keep USB plugged in and let Pilot save its automatic factory backup!).
   - **Skip the `UIPC v4` tab** — WildPilot does **not** need sensor-chip flashing!
5. When Pilot Manager finishes, turn the camera off, unplug USB, and pull the battery for ~5–10 seconds.

### Step 2 — Copy WildPilot onto Your SD Card
1. Plug your camera's SD card into your computer.
2. Copy the **`wildpilot/pilot/`** folder from this repository straight onto the **root** of your SD card so you have:
   ```text
   <SD Card Root>/
   └── pilot/
       ├── modules.json
       ├── pilot_wildcard_looks.so
       └── pilot_wildcard_menu.so
   ```
   *(If you previously tested vanilla Pilot plugins, remove those extra `.so` files from `pilot/` so only the two Wildcard modules and `modules.json` remain.)*
3. **Safely eject** the SD card and insert it back into your a6700.

### Step 3 — Cold Boot & Shoot!
1. Set your mode dial to **Photo / Stills** *(recommended on cold boot so `4K Open Gate (3:2)` expands its 3:2 video buffer cleanly)*.
2. Pull the battery for ~5–10 seconds, reinsert it, and power ON — **no USB cable needed!**
3. Wait ~1 second after the screen wakes up, press **MENU**, and enjoy **Wild Shooting**, **Wild Looks**, and **Wild Setup** automatically on every boot.

---

## Daily Tips & Troubleshooting

- **What if I turn the camera on directly in Video mode — or leave Open Gate ON when I power off?**  
  WildPilot v2.0 handles both automatically! When turning Open Gate ON from Video mode, WildPilot briefly bounces to Playback for ~0.5s behind the scenes so Sony frees its 16:9 memory pool, expands to Open Gate, and hops right back to Video mode. It also saves your Open Gate switch (`og=1` / `og=0`) to `pilot/modules/pilot_wildcard_menu/config.txt` on your SD card, so leaving Open Gate ON means your camera boots straight back into Open Gate even after power-off or a battery swap!
- **Formatting your SD card in-camera:**  
  Sony's in-camera **Format** wipes the SD card (including `pilot/`). Just keep a backup copy of the tiny 3-file `pilot/` folder on your PC/phone (only ~109 KB total!) and copy it back after formatting.
- **Checking boot logs:**  
  WildPilot writes clean diagnostic logs directly to your SD card under:
  - `pilot/log.txt`
  - `pilot/modules/pilot_wildcard_looks/module.log`
  - `pilot/modules/pilot_wildcard_menu/module.log`
- **Temporarily booting 100% stock (without uninstalling Pilot):**  
  Insert any SD card without a `pilot/` folder (or rename `pilot/modules.json`) and pull the battery for 10 seconds.
- **Completely removing Pilot's AP bootloader:**  
  Open official **Pilot Manager → AP Patch → Maintenance → Restore / Uninstall** (using the automatic factory backup Pilot Manager saved on your PC) — or install an official Sony firmware update.

---

## Building & Verifying WildPilot from Source

All WildPilot C source code lives in [`wildpilot/src/`](../wildpilot/src/) and shares the exact verified headers in [`src/`](../src/). You can audit the prebuilt modules offline or rebuild them reproducibly with Zig 0.13+:

```bash
# Offline ELF64, syscall, export, model-tag & SHA-256 audit (no Zig needed)
python3 wildpilot/build_wildpilot.py --verify-only

# Full reproducible AArch64 rebuild from source (requires zig 0.13+)
python3 wildpilot/build_wildpilot.py
```

---

## Credits

WildPilot's auto-boot integration is made possible by the open-source **[Pilot](https://github.com/Himpq/Pilot)** modular bootloader framework (GPLv3) by **Himpq** and contributors.
