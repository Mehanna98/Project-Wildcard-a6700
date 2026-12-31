#!/usr/bin/env python3
"""Offline verification & unit test suite for Project Wildcard a6700 (zero USB contact)."""
from __future__ import annotations

import hashlib
import json
import plistlib
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNNER_DIR = REPO_ROOT / "runner"
TOOLS_DIR = REPO_ROOT / "tools"
for p in (str(RUNNER_DIR), str(TOOLS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import a6700_ram_runner as runner  # noqa: E402
import package_release  # noqa: E402
import wildcard_doctor as doctor  # noqa: E402
import windows_driver as win_drv  # noqa: E402


def _ioreg_entry(cls: str, children=(), **props):
    return dict(props, IOObjectClass=cls, IORegistryEntryChildren=list(children))


def _a6700_msc(pid: int = 0x0E76, disks=("disk4",)):
    media = [
        _ioreg_entry("IOMedia", [_ioreg_entry("IOMedia", **{"BSD Name": f"{d}s1", "Whole": False})], **{"BSD Name": d, "Whole": True})
        for d in disks
    ]
    drv = _ioreg_entry("IOUSBMassStorageInterfaceNub", [_ioreg_entry("IOUSBMassStorageDriver", [_ioreg_entry("IOBlockStorageDriver", media)])])
    iface = _ioreg_entry("IOUSBHostInterface", [drv], idVendor=0x054C, idProduct=pid, bInterfaceClass=8)
    return _ioreg_entry(
        "IOUSBHostDevice",
        [iface],
        idVendor=0x054C,
        idProduct=pid,
        locationID=0x01100000,
        **{"USB Product Name": "ILCE-6700"},
    )


def _a6700_service():
    iface = _ioreg_entry("IOUSBHostInterface", [], idVendor=0x054C, idProduct=0x0336, bInterfaceClass=255)
    return _ioreg_entry(
        "IOUSBHostDevice",
        [iface],
        idVendor=0x054C,
        idProduct=0x0336,
        locationID=0x01100000,
        **{"USB Product Name": "ILCE-6700"},
    )


def _usb_hub(*children):
    port = _ioreg_entry("AppleUSB30HubPort", children)
    return _ioreg_entry("IOUSBHostDevice", [_ioreg_entry("AppleUSB30Hub", [port])], idVendor=0x05E3, idProduct=0x0610)


def _fake_mac_subprocess(tops, unmount_rc: int = 0, calls: list | None = None):
    def run(cmd, **kwargs):
        if calls is not None:
            calls.append(cmd)
        if cmd[0] == "ioreg":
            if tops is None:
                raise OSError("ioreg unavailable")
            return subprocess.CompletedProcess(cmd, 0, stdout=plistlib.dumps(tops, fmt=plistlib.FMT_XML), stderr=b"")
        if cmd[:2] == ["diskutil", "unmountDisk"]:
            return subprocess.CompletedProcess(cmd, unmount_rc, stdout=f"Unmount of all volumes on {cmd[2]}", stderr="")
        raise AssertionError(f"Unexpected subprocess command: {cmd!r}")
    return run


class ZeroFlashAndPayloadTests(unittest.TestCase):
    def test_zero_flash_tree_clean(self):
        doctor.verify_repo_zero_flash_tree(REPO_ROOT)

    def test_pmca_re_pinned_hashes(self):
        commit = doctor.verify_pmca_pin(runner.PMCA_DIR)
        self.assertEqual(commit, "a82f5baaa8e9c3d9f28f94699e860fb2e48cc8e0")

    def test_pmca_re_pin_handles_lf_and_crlf_checkouts(self):
        import shutil

        with tempfile.TemporaryDirectory() as td:
            copy_dir = Path(td) / "pmca_lf"
            shutil.copytree(runner.PMCA_DIR, copy_dir)
            for pyf in copy_dir.rglob("*.py"):
                pyf.write_bytes(pyf.read_bytes().replace(b"\r\n", b"\n"))
            self.assertEqual(doctor.verify_pmca_pin(copy_dir), "a82f5baaa8e9c3d9f28f94699e860fb2e48cc8e0")
            # Tampering with a single code byte must still fail closed!
            target = copy_dir / "pmca" / "usb" / "constants.py"
            target.write_bytes(target.read_bytes() + b"\n# tampered\n")
            with self.assertRaises(doctor.SafetyError):
                doctor.verify_pmca_pin(copy_dir)

    def test_all_20_payloads_verified(self):
        verified = runner.verify_all_payloads()
        self.assertEqual(len(verified), 20)
        names = {Path(v["file"]).name for v in verified}
        self.assertIn("a6700_og_menu_ram.so", names)
        self.assertIn("a6700_looks_pack_ram.so", names)
        self.assertIn("a6700_cc_restore_stock.so", names)
        self.assertIn("a6700_desq_probe_ro.so", names)
        self.assertIn("a6700_desq_ram.so", names)
        self.assertIn("a6700_desq_off_ram.so", names)

    def test_wild_trilogy_5ghz_leica_and_wb_notes_embedded(self):
        menu_bin = (REPO_ROOT / "payloads" / "a6700_og_menu_ram.so").read_bytes()
        looks_bin = (REPO_ROOT / "payloads" / "a6700_looks_pack_ram.so").read_bytes()
        for needle in (
            b"Wildcard Video",
            b"Wild Looks",
            b"Wild Setup",
            b"4K Open Gate (3:2)",
            b"3:2 Playback Fix",
            b"De-Squeeze (1.3x)",
            b"Cine EI / Quick",
            b"SD Speed Bypass",
            b"Power-Off Shutter",
            b"5GHz Wi-Fi",
            b"/libWlanResource.so",
            b"/libNetService.so",
            b"wifi5g=",
        ):
            self.assertIn(needle, menu_bin, f"Missing {needle!r} in a6700_og_menu_ram.so")
        self.assertNotIn(b"FTP Transfer", menu_bin)
        self.assertNotIn(b"Wild Shooting", menu_bin)

        for needle in (
            b"Stock\x00",
            b"FL2 / FL3\x00",
            b"Fujifilm\x00",
            b"Leica\x00",
            b"Leica Classic\x00",
            b"Leica Contemporary\x00",
            b"Leica Eternal\x00",
            b"Leica M9 CCD\x00",
            b"Leica Chrome\x00",
            b"Leica Brass\x00",
            b"Leica Teal\x00",
            b"Leica Mono HC\x00",
            b"a6700_apply_desq",
            b"a6700_get_desq_on",
            b"a6700_get_look_str",
        ):
            self.assertIn(needle, looks_bin, f"Missing {needle!r} in a6700_looks_pack_ram.so")
        self.assertEqual(looks_bin.count(b"Rec WB:"), 16)
        for banned in (b"FX2 (FL2 / FL3)", b"Fujifilm 8-Sim", b"Leica 8-Sim", b"Fuji Slide (ST/PT)"):
            self.assertNotIn(banned, looks_bin, f"Unexpected legacy string {banned!r} in a6700_looks_pack_ram.so")

    def test_android_bundled_payloads_match_root(self):
        android_assets = REPO_ROOT / "android" / "app" / "src" / "main" / "assets" / "payloads"
        for fname in (
            "a6700_looks_pack_ram.so",
            "a6700_og_menu_ram.so",
            "a6700_cc_restore_stock.so",
            "manifest.json",
        ):
            root_bytes = (REPO_ROOT / "payloads" / fname).read_bytes()
            apk_bytes = (android_assets / fname).read_bytes()
            self.assertEqual(root_bytes, apk_bytes, f"Android asset drift in {fname}")

    def test_wildpilot_sd_modules_verified(self):
        wp_script = REPO_ROOT / "wildpilot" / "build_wildpilot.py"
        self.assertTrue(wp_script.is_file(), "Missing wildpilot/build_wildpilot.py")
        res = subprocess.run(
            [sys.executable, str(wp_script), "--verify-only"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, f"WildPilot audit failed:\n{res.stdout}\n{res.stderr}")
        self.assertIn("passed 100%", res.stdout)

    def test_mac_scripts_strict_lf(self):
        for fname in ("Project_Wildcard_a6700.command", "setup_mac.command"):
            p = REPO_ROOT / "mac" / fname
            raw = p.read_bytes()
            self.assertTrue(raw.startswith(b"#!/usr/bin/env bash\n"), f"{fname} missing LF bash shebang")
            self.assertNotIn(b"\r", raw, f"{fname} contains CRLF!")

    def test_no_unwanted_exe_in_repo(self):
        exes = [
            p for p in REPO_ROOT.rglob("*.exe")
            if ".venv" not in p.parts and ".git" not in p.parts and "bin" not in p.parts
        ]
        self.assertEqual(exes, [], f"Unexpected executables tracked in repo: {exes}")

    def test_fuji_v41_zero_picture_profile_slots(self):
        import re

        hdr = (REPO_ROOT / "src" / "a6700_fuji_spec.h").read_text(encoding="utf-8")
        self.assertIn("a6700_fuji_ram_v4_1_clean_slots_8looks", hdr)
        self.assertRegex(hdr, r"#define\s+FUJI_DESC_COUNT\s+12U")
        self.assertRegex(hdr, r"#define\s+FUJI_AUX_DESC_COUNT\s+6U")
        self.assertRegex(hdr, r"#define\s+FUJI_MODE_COUNT\s+3U")
        # Ensure zero descriptor addresses in Picture Profile range desc[20..36]
        base = 0x2088C294
        pp_addrs = {f"0x{base + i * 0x48:08x}" for i in range(20, 37)}
        found = set(re.findall(r"0x2088[0-9a-f]{4}", hdr.lower()))
        self.assertEqual(found & pp_addrs, set(), f"Forbidden PP slot address found: {found & pp_addrs}")


class DoctorAndSafetyTests(unittest.TestCase):
    def test_bionz_x_blocklist(self):
        for pid in (0x0C68, 0x0C9F, 0x0C9B, 0x0C34, 0x0D0A):
            with self.assertRaises(doctor.SafetyError):
                doctor.check_no_blocked_bionz_x([pid])
        # a6700 PIDs must pass cleanly
        doctor.check_no_blocked_bionz_x([0x0E76, 0x0336, 0x096F])

    def test_recommend_next_action_states(self):
        msg_none = doctor.recommend_next_action([], platform="win32")
        self.assertIn("Mass Storage", msg_none)

        msg_off = doctor.recommend_next_action([{"pid": 0x096F, "libusb_ready": False}], platform="win32")
        self.assertIn("Powered OFF", msg_off)

        msg_mtp = doctor.recommend_next_action([{"pid": 0x0E77, "libusb_ready": False}], platform="win32")
        self.assertIn("MTP", msg_mtp)

        msg_usbstor = doctor.recommend_next_action(
            [{"pid": 0x0E76, "service": "usbstor", "libusb_ready": False}],
            platform="win32",
        )
        self.assertIn("00_Setup_WinUSB_Driver.cmd", msg_usbstor)

        msg_ready_win = doctor.recommend_next_action(
            [{"pid": 0x0E76, "service": "winusb", "libusb_ready": True}],
            platform="win32",
        )
        self.assertIn("Project_Wildcard_a6700.cmd", msg_ready_win)

        msg_ready_mac = doctor.recommend_next_action(
            [{"pid": 0x0E76, "service": "macos-usb", "libusb_ready": True}],
            platform="darwin",
        )
        self.assertIn("Project_Wildcard_a6700.command", msg_ready_mac)

    def test_parse_oem_infs(self):
        sample = "\n  oem12.inf \nOEM45.INF\noem12.inf\ninvalid.inf\n../evil.inf\n"
        self.assertEqual(win_drv.parse_oem_infs(sample), ["oem12.inf", "OEM45.INF"])

    def test_cli_dry_run_and_doctor_json(self):
        dry = subprocess.run(
            [sys.executable, "-I", "-B", str(RUNNER_DIR / "a6700_ram_runner.py"), "--dry-run"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("ALL 20 PAYLOADS VERIFIED", dry.stdout)

        doc = subprocess.run(
            [sys.executable, "-I", "-B", str(RUNNER_DIR / "a6700_ram_runner.py"), "--doctor", "--json"],
            capture_output=True,
            text=True,
            check=True,
        )
        parsed = json.loads(doc.stdout)
        self.assertTrue(parsed["zero_flash_tree_verified"])
        self.assertEqual(parsed["payloads_verified"], 20)
        self.assertTrue(parsed["bionz_x_guard_ok"])


class MacTakeoverAndMockE2ETests(unittest.TestCase):
    def test_ioreg_hub_and_unmount(self):
        calls = []
        unmounted = runner.prepare_macos_usb(
            euid_fn=lambda: 0,
            run_fn=_fake_mac_subprocess([_usb_hub(_a6700_msc())], calls=calls),
            sleep_fn=lambda _s: None,
        )
        self.assertEqual(unmounted, ["disk4"])
        self.assertIn(["diskutil", "unmountDisk", "/dev/disk4"], calls)

    def test_prepare_macos_blocks_bionz_x(self):
        with self.assertRaises(doctor.SafetyError):
            runner.prepare_macos_usb(
                euid_fn=lambda: 0,
                run_fn=_fake_mac_subprocess([_a6700_msc(pid=0x0C68)]),
                sleep_fn=lambda _s: None,
            )

    def test_prepare_macos_skips_service_mode(self):
        calls = []
        unmounted = runner.prepare_macos_usb(
            euid_fn=lambda: 501,
            run_fn=_fake_mac_subprocess([_a6700_service()], calls=calls),
            sleep_fn=lambda _s: None,
        )
        self.assertEqual(unmounted, [])
        self.assertFalse(any(c[0] == "diskutil" for c in calls))

    def test_cmd_wildcard_one_session_mock_e2e(self):
        fake_fs: dict[str, bytes] = {}
        state = {"sessions": 0, "runs": []}

        class MockChannel:
            def __init__(self, allowed):
                self.allowed = set(allowed)

            def __enter__(self):
                state["sessions"] += 1
                return self

            def __exit__(self, *a):
                pass

            def read(self, n, missing=False):
                return fake_fs.get(n)

            def write(self, n, data):
                fake_fs[n] = data

            def remove(self, n):
                fake_fs.pop(n, None)

            def run_module(self, blob, stage_name, out_name="rampatch.result", trigger_name="libJit.so", force=False, **kw):
                fake_fs[stage_name] = blob
                fake_fs[trigger_name] = blob
                state["runs"].append(hashlib.sha256(blob).hexdigest())
                fake_fs[out_name] = b"RESULT=APPLY_OK feature=wildcard\n"
                return fake_fs[out_name], {}

        class MockJiritsu:
            Channel = MockChannel

        orig_logs = runner.LOGS_DIR
        try:
            with tempfile.TemporaryDirectory() as td:
                runner.LOGS_DIR = Path(td)
                results = runner.cmd_wildcard(jiritsu_mod=MockJiritsu)
                self.assertEqual(len(results), 2)
                self.assertEqual(state["sessions"], 1)
                self.assertEqual(len(state["runs"]), 2)
                self.assertEqual(len(fake_fs), 0)
        finally:
            runner.LOGS_DIR = orig_logs


class ReleasePackagerTests(unittest.TestCase):
    def test_desktop_zip_preserves_mac_exec_bits(self):
        with tempfile.TemporaryDirectory() as td:
            out_zip = Path(td) / "Project_Wildcard_a6700_Desktop.zip"
            info = package_release.build_desktop_zip(out_zip, repo_root=REPO_ROOT)
            self.assertGreater(info["files"], 30)
            with zipfile.ZipFile(out_zip, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("Project_Wildcard_a6700/mac/Project_Wildcard_a6700.command", names)
                self.assertIn("Project_Wildcard_a6700/windows/00_Setup_WinUSB_Driver.cmd", names)
                self.assertIn("Project_Wildcard_a6700/windows/99_Restore_Normal_Windows_USB.cmd", names)
                self.assertIn("Project_Wildcard_a6700/windows/Project_Wildcard_a6700.cmd", names)
                self.assertNotIn("Project_Wildcard_a6700/android/settings.gradle.kts", names)
                zi = zf.getinfo("Project_Wildcard_a6700/mac/Project_Wildcard_a6700.command")
                self.assertEqual(zi.create_system, 3)
                self.assertEqual((zi.external_attr >> 16) & 0o777, 0o755)


class WildcardV2UpgradesTests(unittest.TestCase):
    def test_v2_sq_guard_ddx_and_stock_restore_embedded(self):
        menu_bin = (REPO_ROOT / "payloads" / "a6700_og_menu_ram.so").read_bytes()
        looks_bin = (REPO_ROOT / "payloads" / "a6700_looks_pack_ram.so").read_bytes()
        restore_bin = (REPO_ROOT / "payloads" / "a6700_cc_restore_stock.so").read_bytes()
        self.assertIn(b"Exit S&Q\x00", menu_bin)
        self.assertIn(b"a6700_apply_og_ddx\x00", menu_bin)
        self.assertIn(b"a6700_apply_og_ddx\x00", looks_bin)
        self.assertIn(b"a6700_apply_dmmyc\x00", menu_bin)
        self.assertIn(b"a6700_apply_dmmyc\x00", looks_bin)
        # Verify 50p/60p 21-buffer playback sites (ycpool + underflow + dmmyc) & smooth bounce logger
        wp_menu = (REPO_ROOT / "wildpilot" / "pilot" / "pilot_wildcard_menu.so").read_bytes()
        for blob_name, blob in (("og_menu", menu_bin), ("wildpilot_menu", wp_menu)):
            self.assertIn(bytes([0xe9, 0x82, 0x5d, 0x11]), blob, f"{blob_name} missing 50p YC pool cutoff")
            self.assertIn(bytes([0x1f, 0x0d, 0x00, 0x71]), blob, f"{blob_name} missing 50p underflow tolerance")
        self.assertIn(b"WILDCARD_OG_START\x00", wp_menu)
        self.assertIn(b"WILDCARD_OG_DONE\x00", wp_menu)
        # Verify exact Sony factory slot 28 & 29 constants (Issue #12 / PR #13) are present
        s28 = bytes([0xe5, 0xff, 0x09, 0x00, 0xe5, 0xff, 0x09, 0x00, 0xc0, 0xff, 0xc0, 0xff, 0xc0, 0xff, 0xc0, 0xff])
        s29 = bytes([0xd9, 0xff, 0x0b, 0x00, 0xd9, 0xff, 0x0b, 0x00, 0xc0, 0xff, 0xc0, 0xff, 0xc0, 0xff, 0xc0, 0xff])
        for name, blob in (("restore", restore_bin), ("looks", looks_bin)):
            self.assertIn(s28, blob, f"{name} missing factory slot 28 bytes")
            self.assertIn(s29, blob, f"{name} missing factory slot 29 bytes")

    def test_v21_root_cause_fixes_and_binary_safety(self):
        # 1. APPFW_SEQ_IS_RUNNING_OFF (0x32C7694 = CANCEL_SEQUENCE!) must be completely GONE,
        #    and APPFW_SEQ_FIND_PENDING_OFF (0x328BA30) used in both reload helpers.
        for src_path in (
            REPO_ROOT / "wildpilot" / "src" / "pilot_wildcard_menu.c",
            REPO_ROOT / "src" / "a6700_og_menu_ram.c",
        ):
            src_txt = src_path.read_text(encoding="utf-8")
            self.assertNotIn("32c7694", src_txt.lower(), f"{src_path.name} still references CANCEL_SEQUENCE 0x32C7694!")
            self.assertIn("0x328BA30ULL", src_txt, f"{src_path.name} missing APPFW_SEQ_FIND_PENDING_OFF 0x328BA30")
            self.assertNotIn("is_running_fn", src_txt, f"{src_path.name} still declares is_running_fn")

        wp_menu = (REPO_ROOT / "wildpilot" / "pilot" / "pilot_wildcard_menu.so").read_bytes()
        og_menu = (REPO_ROOT / "payloads" / "a6700_og_menu_ram.so").read_bytes()
        looks_bin = (REPO_ROOT / "payloads" / "a6700_looks_pack_ram.so").read_bytes()

        # 2. MenuUI v0.4.0 (v1) + toast + MoviePlayer::PbStart/ChangeContents self-heal hooks + IPI-IF strings
        for sym in (
            b"pilot_ui_register_menu_v1\x00",
            b"pilot_ui_register_menu_v2\x00",
            b"pilot_ui_text_show_v1\x00",
            b"WILDCARD_PB_HEAL\x00",
            b"WILDCARD_IPIIF_GUARD\x00",
        ):
            self.assertIn(sym, wp_menu, f"pilot_wildcard_menu.so missing {sym!r}")
        for sym in (b"a6700_set_ipiif_force\x00", b"a6700_mark_lcd_dirty\x00"):
            self.assertIn(sym, og_menu, f"a6700_og_menu_ram.so missing {sym!r}")
            self.assertIn(sym, looks_bin, f"a6700_looks_pack_ram.so missing {sym!r}")

        # 3. MoviePlayer::PbStart (0xe05f0) and ChangeContents (0xdee40) prologue guards in .rodata
        self.assertIn(bytes([0xFD, 0x7B, 0xBC, 0xA9, 0x81, 0x01, 0x80, 0x52]), wp_menu)
        self.assertIn(bytes([0xFD, 0x7B, 0xBB, 0xA9, 0x81, 0x01, 0x80, 0x52]), wp_menu)

        # 4. AArch64 movz/movk immediates: 0x011E0F4A (IPI-IF force), 0x01214752 (LCD dirty),
        #    0x2ABA18 (PbStart GOT), 0x2AA4C8 (ChangeContents GOT)
        def mov_imms(elf: bytes) -> set[int]:
            regs: dict[int, int] = {}
            out: set[int] = set()
            for off in range(0, len(elf) - 3, 4):
                w = struct.unpack_from("<I", elf, off)[0]
                if ((w >> 23) & 0x3F) == 0b100101:
                    opc, hw, imm16, rd = (w >> 29) & 3, (w >> 21) & 3, (w >> 5) & 0xFFFF, w & 0x1F
                    if opc == 2:
                        regs[rd] = imm16 << (hw * 16)
                        out.add(regs[rd])
                    elif opc == 3 and rd in regs:
                        mask = 0xFFFF << (hw * 16)
                        regs[rd] = (regs[rd] & ~mask) | (imm16 << (hw * 16))
                        out.add(regs[rd])
                elif ((w >> 24) & 0x1F) == 0b10001 and ((w >> 22) & 3) in (0, 1):
                    op = (w >> 30) & 1
                    sh = 12 if ((w >> 22) & 1) else 0
                    imm12 = ((w >> 10) & 0xFFF) << sh
                    rn, rd = (w >> 5) & 0x1F, w & 0x1F
                    if rn in regs:
                        regs[rd] = regs[rn] - imm12 if op else regs[rn] + imm12
                        out.add(regs[rd])
            return out

        wp_imms = mov_imms(wp_menu)
        lp_imms = mov_imms(looks_bin)
        for addr in (0x011E0F4A, 0x01214752, 0x2ABA18, 0x2AA4C8):
            self.assertIn(addr, wp_imms, f"pilot_wildcard_menu.so missing AArch64 immediate {hex(addr)}")
        for addr in (0x011E0F4A, 0x01214752):
            self.assertIn(addr, lp_imms, f"a6700_looks_pack_ram.so missing AArch64 immediate {hex(addr)}")

        # 5. All 7 ZpdController L0 SensorIF height words + 4 extra LCD/EVF/HDMI AF rects embedded
        zpd_specs = [
            (0x00D4AC00, b"\x56\x00\x00\x00", b"\x62\x00\x00\x00"),
            (0x00D4AC10, b"\xAF\x0D\x00\x00", b"\xCB\x0F\x00\x00"),
            (0x00D4AC24, b"\x12\x00\x92\x00", b"\x12\x00\x9E\x00"),
            (0x00D4AE80, b"\xE1\x0D\x00\x00", b"\xF1\x0F\x00\x00"),
            (0x00D4B0E0, b"\x54\x00\x00\x00", b"\x60\x00\x00\x00"),
            (0x00D4B0F0, b"\xED\x0C\x00\x00", b"\x39\x0F\x00\x00"),
            (0x00D4B104, b"\x12\x00\x90\x00", b"\x12\x00\x9C\x00"),
        ]
        for bname, blob in (("pilot_wildcard_menu.so", wp_menu), ("a6700_og_menu_ram.so", og_menu)):
            for va, stk, tgt in zpd_specs:
                self.assertIn(struct.pack("<I", va), blob, f"{bname} missing ZPD VA {hex(va)}")
                self.assertIn(stk, blob, f"{bname} missing ZPD stock for {hex(va)}")
                self.assertIn(tgt, blob, f"{bname} missing ZPD target for {hex(va)}")
            for rect_va in (0x00E99E88, 0x00E99EE8, 0x00E99E48, 0x00E99EA8):
                self.assertIn(struct.pack("<I", rect_va), blob, f"{bname} missing AF rect VA {hex(rect_va)}")

    def test_android_assets_payloads_synced_with_manifest(self):
        manifest = runner.load_manifest_hashes()
        assets_dir = REPO_ROOT / "android" / "app" / "src" / "main" / "assets" / "payloads"
        assets_manifest = json.loads((assets_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(
            {m["file"]: m["sha256"] for m in assets_manifest["modules"]},
            manifest,
        )
        for fn in (
            "a6700_looks_pack_ram.so",
            "a6700_og_menu_ram.so",
            "a6700_cc_restore_stock.so",
            "a6700_shutter_ram.so",
            "a6700_sd_bypass_ram.so",
            "a6700_cine_ei_ram.so",
            "a6700_desq_ram.so",
            "a6700_fl23_ram.so",
            "a6700_fuji_ram.so",
        ):
            p = assets_dir / fn
            self.assertTrue(p.is_file(), f"Missing Android asset {fn}")
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), manifest[fn])

    def test_saved_preset_roundtrip_and_step_ordering(self):
        with tempfile.TemporaryDirectory() as td:
            pfile = Path(td) / "wildcard_preset.json"
            saved = {"shutter": True, "sd_bypass": True, "cine_ei": False, "desq": True, "look": "fuji"}
            runner.save_preset(saved, path=pfile)
            loaded = runner.load_saved_preset(path=pfile)
            self.assertEqual(loaded, saved)
            steps = runner.build_wildcard_steps(loaded)
            files = [s[1] for s in steps]
            self.assertEqual(
                files,
                [
                    "a6700_looks_pack_ram.so",
                    "a6700_fuji_ram.so",
                    "a6700_shutter_ram.so",
                    "a6700_sd_bypass_ram.so",
                    "a6700_desq_ram.so",
                    "a6700_og_menu_ram.so",
                ],
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
