#!/usr/bin/env python3
"""build_wildpilot.py -- Reproducibly cross-compile & offline-audit WildPilot SD modules.

Usage:
  python3 wildpilot/build_wildpilot.py                 # Rebuild from C source (requires zig 0.13+) & audit
  python3 wildpilot/build_wildpilot.py --verify-only   # Offline ELF, syscall, export & SHA-256 audit only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

WP_DIR = Path(__file__).resolve().parent
REPO_ROOT = WP_DIR.parent
WP_SRC = WP_DIR / "src"
CORE_SRC = REPO_ROOT / "src"
PILOT_DIR = WP_DIR / "pilot"
MANIFEST_PATH = WP_DIR / "manifest.json"


def find_zig() -> str | None:
    env_zig = os.environ.get("ZIG_EXE")
    if env_zig and Path(env_zig).is_file():
        return env_zig
    which_zig = shutil.which("zig")
    if which_zig:
        return which_zig
    local_win = Path(r"M:\AI\Claude Code\a6700-cine-ei\study\tools\zig-windows-x86_64-0.13.0\zig.exe")
    if local_win.is_file():
        return str(local_win)
    return None


def compile_one(zig_exe: str, name: str, src: Path, out: Path) -> dict:
    obj = WP_DIR / f"{name}.o"
    cc_cmd = [
        zig_exe, "cc",
        "-target", "aarch64-linux-gnu",
        "-Os",
        "-Wall", "-Wextra", "-Werror",
        "-fPIC",
        "-ffreestanding",
        "-fno-builtin",
        "-fno-stack-protector",
        "-fno-asynchronous-unwind-tables",
        "-fno-unwind-tables",
        "-mno-outline-atomics",
        "-fvisibility=hidden",
        "-DPILOT_MODEL_A6700=1",
        f"-I{WP_SRC}",
        f"-I{CORE_SRC}",
        "-c", str(src),
        "-o", str(obj),
    ]
    ld_cmd = [
        zig_exe, "ld.lld",
        "-shared",
        "-z", "defs",
        "--no-undefined",
        "--build-id=none",
        "-z", "max-page-size=4096",
        "--strip-all",
        str(obj),
        "-o", str(out),
    ]
    print(f"[BUILD] {name} -> {out.relative_to(REPO_ROOT)}")
    r1 = subprocess.run(cc_cmd, capture_output=True, text=True)
    if r1.returncode != 0:
        sys.stderr.write(r1.stdout + r1.stderr)
        raise SystemExit(f"Compile failed for {name}")
    r2 = subprocess.run(ld_cmd, capture_output=True, text=True)
    if obj.exists():
        obj.unlink()
    if r2.returncode != 0:
        sys.stderr.write(r2.stdout + r2.stderr)
        raise SystemExit(f"Link failed for {name}")
    data = out.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    print(f"  [OK] {out.name}: {len(data):,} bytes, sha256={sha}")
    return {"file": f"pilot/{out.name}", "size": len(data), "sha256": sha}


def audit_module(
    path: Path,
    expected_exports: list[str],
    allowed_syscalls: set[int],
    required_strings: list[bytes],
    forbidden_strings: list[bytes],
) -> None:
    data = path.read_bytes()
    assert data[:4] == b"\x7fELF", f"{path.name}: not ELF"
    assert data[4] == 2 and data[5] == 1, f"{path.name}: not ELF64 little-endian"
    e_type, e_machine = struct.unpack_from("<HH", data, 16)
    assert e_type == 3 and e_machine == 183, f"{path.name}: not AArch64 ET_DYN"
    assert len(data) < 2 * 1024 * 1024, f"{path.name}: exceeds Pilot 2 MB limit"

    e_shoff, = struct.unpack_from("<Q", data, 40)
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 58)
    shs = [struct.unpack_from("<IIQQQQIIQQ", data, e_shoff + i * e_shentsize) for i in range(e_shnum)]
    shstr = data[shs[e_shstrndx][4]:shs[e_shstrndx][4] + shs[e_shstrndx][5]]
    secs = {shstr[s[0]:shstr.find(b"\x00", s[0])].decode(): s for s in shs}

    dyn = secs[".dynamic"]
    dt_needed = dt_init = dt_textrel = 0
    for off in range(dyn[4], dyn[4] + dyn[5], 16):
        tag, val = struct.unpack_from("<qQ", data, off)
        if tag == 0:
            break
        if tag == 1:
            dt_needed += 1
        elif tag == 12:
            dt_init = val
        elif tag == 22:
            dt_textrel += 1
    assert dt_needed == 0, f"{path.name}: DT_NEEDED={dt_needed}"
    assert dt_init == 0, f"{path.name}: DT_INIT={hex(dt_init)} (Pilot modules must not use -init)"
    assert dt_textrel == 0, f"{path.name}: DT_TEXTREL={dt_textrel}"

    if ".rela.dyn" in secs:
        rd = secs[".rela.dyn"]
        for off in range(rd[4], rd[4] + rd[5], 24):
            r_offset, r_info, _ = struct.unpack_from("<QQq", data, off)
            rtype = r_info & 0xFFFFFFFF
            assert rtype == 1027, f"{path.name}: forbidden reloc type {rtype} at {hex(r_offset)}"

    dynsym, dynstr = secs[".dynsym"], secs[".dynstr"]
    dstr = data[dynstr[4]:dynstr[4] + dynstr[5]]
    exports: dict[str, tuple[int, int, int]] = {}
    for off in range(dynsym[4], dynsym[4] + dynsym[5], 24):
        st_name, st_info, _, st_shndx, st_value, st_size = struct.unpack_from("<IBBHQQ", data, off)
        if st_shndx != 0 and (st_info >> 4) in (1, 2):
            nm = dstr[st_name:dstr.find(b"\x00", st_name)].decode()
            exports[nm] = (st_shndx, st_value, st_size)
    for exp in expected_exports:
        assert exp in exports, f"{path.name}: missing export {exp!r}"

    # Verify model isolation tag payload == "a6700\0"
    shndx, val, sz = exports["pilot_module_model_a6700"]
    sec = shs[shndx]
    foff = sec[4] + (val - sec[3])
    assert data[foff:foff + sz] == b"a6700\x00", f"{path.name}: unexpected pilot_module_model_a6700"

    # Verify exact syscall surface (zero write, zero unlinkat, zero pwrite64)
    text_s = secs[".text"]
    text = data[text_s[4]:text_s[4] + text_s[5]]
    insns = [struct.unpack_from("<I", text, i)[0] for i in range(0, len(text), 4)]
    svc_sites = [i for i, w in enumerate(insns) if w == 0xD4000001]
    assert svc_sites, f"{path.name}: no svc #0 found"
    found_nrs: set[int] = set()
    for i in svc_sites:
        nr = None
        for back in range(1, 16):
            if i - back < 0:
                break
            pw = insns[i - back]
            if (pw & 0x7FE0001F) == 0x52800008:
                nr = (pw >> 5) & 0xFFFF
                break
        assert nr is not None, f"{path.name}: unresolved syscall number at svc index {i}"
        found_nrs.add(nr)
    assert found_nrs == allowed_syscalls, f"{path.name}: syscalls {sorted(found_nrs)} != {sorted(allowed_syscalls)}"

    for rs in required_strings:
        assert rs in data, f"{path.name}: missing required marker {rs!r}"
    for fs in forbidden_strings:
        assert fs not in data, f"{path.name}: forbidden string present {fs!r}"

    print(
        f"  [AUDIT PASS] {path.name}: {len(data):,} B, DT_NEEDED=0, DT_INIT=0, "
        f"GLOB_DAT=0, syscalls={sorted(found_nrs)}, exports={len(exports)}"
    )


def verify_all() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    mj_raw = (PILOT_DIR / "modules.json").read_bytes()
    assert not mj_raw.startswith(b"\xef\xbb\xbf"), "modules.json must not have UTF-8 BOM"
    assert b"\r" not in mj_raw, "modules.json must use LF line endings"
    mj = json.loads(mj_raw.decode("utf-8"))
    assert mj == {"modules": ["pilot_wildcard_looks.so", "pilot_wildcard_menu.so"]}

    for entry in manifest["modules"]:
        p = WP_DIR / entry["file"]
        assert p.is_file(), f"Missing {p}"
        raw = p.read_bytes()
        assert len(raw) == entry["size"], f"Size mismatch for {p.name}"
        assert hashlib.sha256(raw).hexdigest() == entry["sha256"], f"SHA-256 mismatch for {p.name}"

    looks_so = PILOT_DIR / "pilot_wildcard_looks.so"
    menu_so = PILOT_DIR / "pilot_wildcard_menu.so"
    audit_module(
        looks_so,
        expected_exports=[
            "pilot_module_init",
            "pilot_module_model_a6700",
            "a6700_looks_cp_init",
            "a6700_get_look_pack",
            "a6700_apply_look_pack",
            "a6700_get_look_str",
            "a6700_get_desq_on",
            "a6700_apply_desq",
        ],
        allowed_syscalls={56, 57, 63, 215, 222},
        required_strings=[
            b"FL2 / FL3", b"Fujifilm", b"Leica",
            b"Classic Chrome", b"Leica Classic", b"Leica Contemporary",
            b"Leica Eternal", b"Leica M9 CCD", b"Leica Mono HC",
            b"Rec WB:", b"WILDCARD_LOOKS",
        ],
        forbidden_strings=[b"/tmp/jiritsu", b"FX2 (FL2 / FL3)", b"8-Sim", b"FTP Transfer"],
    )
    assert looks_so.read_bytes().count(b"Rec WB:") == 16

    audit_module(
        menu_so,
        expected_exports=["pilot_module_init", "pilot_module_model_a6700"],
        allowed_syscalls={56, 57, 63, 67, 215, 222, 226},
        required_strings=[
            b"Wild Shooting", b"Wild Looks", b"Wild Setup",
            b"4K Open Gate (3:2)", b"3:2 Playback Fix", b"De-Squeeze (1.3x)",
            b"Cine EI / Quick", b"SD Speed Bypass", b"Power-Off Shutter",
            b"5GHz Wi-Fi", b"Creative Look Pack", b"Boot Stills", b"Init...",
            b"Exit S&Q", b"pilot_ui_register_menu_v2",
            b"WILDCARD_MENU",
        ],
        forbidden_strings=[b"/tmp/jiritsu", b"FTP Transfer", b"FX2 (FL2 / FL3)", b"8-Sim"],
    )
    print("[OK] WildPilot offline safety & manifest verification passed 100%!")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify-only", action="store_true", help="Only audit prebuilt modules and manifest")
    args = ap.parse_args()

    if not args.verify_only:
        zig_exe = find_zig()
        if not zig_exe:
            raise SystemExit("zig 0.13+ not found on PATH (set ZIG_EXE or pass --verify-only)")
        PILOT_DIR.mkdir(parents=True, exist_ok=True)
        e1 = compile_one(zig_exe, "pilot_wildcard_looks", WP_SRC / "pilot_wildcard_looks.c", PILOT_DIR / "pilot_wildcard_looks.so")
        e2 = compile_one(zig_exe, "pilot_wildcard_menu", WP_SRC / "pilot_wildcard_menu.c", PILOT_DIR / "pilot_wildcard_menu.so")
        manifest = {
            "name": "WildPilot",
            "version": "2.0",
            "target": "Sony ILCE-6700 (a6700) FW v2.00 + Pilot v0.2.2 AP-only",
            "pilot_abi_version": 2,
            "modules": [e1, e2],
        }
        MANIFEST_PATH.write_bytes((json.dumps(manifest, indent=2) + "\n").encode("utf-8"))

    verify_all()


if __name__ == "__main__":
    main()
