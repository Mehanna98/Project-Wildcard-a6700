package com.wildcard.a6700

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbManager
import android.os.Build
import android.os.Bundle
import android.view.View
import android.view.WindowManager
import android.widget.CheckBox
import android.widget.RadioGroup
import android.widget.ScrollView
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import com.google.android.material.button.MaterialButton
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull

class MainActivity : AppCompatActivity() {

    companion object {
        private const val ACTION_USB_PERMISSION = "com.wildcard.a6700.USB_PERMISSION"
        private const val PREFS_NAME = "wildcard_presets"
        private const val PAYLOAD_LOOKS = "a6700_looks_pack_ram.so"
        private const val PAYLOAD_MENUS = "a6700_og_menu_ram.so"
        private const val PAYLOAD_RESTORE = "a6700_cc_restore_stock.so"
        private const val PAYLOAD_SHUTTER = "a6700_shutter_ram.so"
        private const val PAYLOAD_SD = "a6700_sd_bypass_ram.so"
        private const val PAYLOAD_CINE = "a6700_cine_ei_ram.so"
        private const val PAYLOAD_DESQ = "a6700_desq_ram.so"
        private const val PAYLOAD_FL23 = "a6700_fl23_ram.so"
        private const val PAYLOAD_FUJI = "a6700_fuji_ram.so"
    }

    private lateinit var usbManager: UsbManager
    private lateinit var tvUsbStatus: TextView
    private lateinit var tvLog: TextView
    private lateinit var scrollLog: ScrollView
    private lateinit var btnLoad: MaterialButton
    private lateinit var btnGuide: MaterialButton
    private lateinit var btnClean: MaterialButton
    private lateinit var btnRestore: MaterialButton
    private lateinit var btnSelfTest: MaterialButton
    private lateinit var cbPresetShutter: CheckBox
    private lateinit var cbPresetSd: CheckBox
    private lateinit var cbPresetCine: CheckBox
    private lateinit var cbPresetDesq: CheckBox
    private lateinit var rgPresetLook: RadioGroup

    private var busy = false
    private var pendingPermDeviceId: Int? = null
    private var pendingPermDeferred: CompletableDeferred<Boolean>? = null

    private val usbReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            when (intent.action) {
                ACTION_USB_PERMISSION -> {
                    val dev = extractUsbDevice(intent)
                    val granted = intent.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false)
                    val wanted = pendingPermDeviceId
                    if (wanted != null && (dev == null || dev.deviceId == wanted)) {
                        pendingPermDeferred?.complete(granted)
                        pendingPermDeferred = null
                        pendingPermDeviceId = null
                    }
                    refreshUsbStatus()
                }
                UsbManager.ACTION_USB_DEVICE_ATTACHED,
                UsbManager.ACTION_USB_DEVICE_DETACHED -> {
                    refreshUsbStatus()
                }
            }
        }
    }

    @Suppress("DEPRECATION")
    private fun extractUsbDevice(intent: Intent): UsbDevice? {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            intent.getParcelableExtra(UsbManager.EXTRA_DEVICE, UsbDevice::class.java)
        } else {
            intent.getParcelableExtra(UsbManager.EXTRA_DEVICE)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        usbManager = getSystemService(Context.USB_SERVICE) as UsbManager
        tvUsbStatus = findViewById(R.id.tvUsbStatus)
        tvLog = findViewById(R.id.tvLog)
        scrollLog = findViewById(R.id.scrollLog)
        btnLoad = findViewById(R.id.btnLoadWildcard)
        btnGuide = findViewById(R.id.btnGuide)
        btnClean = findViewById(R.id.btnClean)
        btnRestore = findViewById(R.id.btnRestoreLooks)
        btnSelfTest = findViewById(R.id.btnSelfTest)
        cbPresetShutter = findViewById(R.id.cbPresetShutter)
        cbPresetSd = findViewById(R.id.cbPresetSd)
        cbPresetCine = findViewById(R.id.cbPresetCine)
        cbPresetDesq = findViewById(R.id.cbPresetDesq)
        rgPresetLook = findViewById(R.id.rgPresetLook)

        loadPresetPrefs()
        val saveListener = { savePresetPrefs() }
        cbPresetShutter.setOnCheckedChangeListener { _, _ -> saveListener() }
        cbPresetSd.setOnCheckedChangeListener { _, _ -> saveListener() }
        cbPresetCine.setOnCheckedChangeListener { _, _ -> saveListener() }
        cbPresetDesq.setOnCheckedChangeListener { _, _ -> saveListener() }
        rgPresetLook.setOnCheckedChangeListener { _, _ -> saveListener() }

        val filter = IntentFilter().apply {
            addAction(ACTION_USB_PERMISSION)
            addAction(UsbManager.ACTION_USB_DEVICE_ATTACHED)
            addAction(UsbManager.ACTION_USB_DEVICE_DETACHED)
        }
        ContextCompat.registerReceiver(this, usbReceiver, filter, ContextCompat.RECEIVER_NOT_EXPORTED)

        btnLoad.setOnClickListener { runLoadWildcard() }
        btnGuide.setOnClickListener { showMenuGuideDialog() }
        btnClean.setOnClickListener { runCleanScratch() }
        btnRestore.setOnClickListener { confirmRestoreStock() }
        btnSelfTest.setOnClickListener { runOfflineSelfTest() }

        appendLog("Project Wildcard a6700 (Android USB-OTG v2.4.0)")
        appendLog("100% Zero-Flash RAM-Only · Sony ILCE-6700 FW v2.00")
        appendLog("Hot-Pixel Fix + S&Q Auto-Guard + Saved Startup Presets")
        appendLog("--------------------------------------------------")
        refreshUsbStatus()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        refreshUsbStatus()
    }

    override fun onDestroy() {
        super.onDestroy()
        try {
            unregisterReceiver(usbReceiver)
        } catch (_: Exception) {
        }
    }

    private fun refreshUsbStatus() {
        val sony = usbManager.deviceList.values.filter { it.vendorId == SonyUsbSession.SONY_VID }
        val svc = sony.firstOrNull { it.productId == SonyUsbSession.SVC_PID }
        val msc = sony.firstOrNull { it.productId == SonyUsbSession.MSC_PID }
        when {
            svc != null -> {
                tvUsbStatus.text = "USB Ready: Sony Service Mode (054C:0336)"
                tvUsbStatus.setTextColor(ContextCompat.getColor(this, R.color.status_ready))
            }
            msc != null -> {
                tvUsbStatus.text = "USB Ready: Sony ILCE-6700 MSC (054C:0E76)"
                tvUsbStatus.setTextColor(ContextCompat.getColor(this, R.color.status_ready))
            }
            sony.isNotEmpty() -> {
                val p = sony.first()
                tvUsbStatus.text = "USB Detected: Sony 054C:${"%04X".format(p.productId)}"
                tvUsbStatus.setTextColor(ContextCompat.getColor(this, R.color.status_wait))
            }
            else -> {
                tvUsbStatus.text = "USB Status: Waiting for Sony a6700 (MSC)..."
                tvUsbStatus.setTextColor(ContextCompat.getColor(this, R.color.status_wait))
            }
        }
    }

    private fun appendLog(line: String) {
        runOnUiThread {
            if (tvLog.text.isNotEmpty()) tvLog.append("\n")
            tvLog.append(line)
            scrollLog.post { scrollLog.fullScroll(View.FOCUS_DOWN) }
        }
    }

    private fun setBusy(active: Boolean) {
        runOnUiThread {
            busy = active
            btnLoad.isEnabled = !active
            btnGuide.isEnabled = !active
            btnClean.isEnabled = !active
            btnRestore.isEnabled = !active
            btnSelfTest.isEnabled = !active
            cbPresetShutter.isEnabled = !active
            cbPresetSd.isEnabled = !active
            cbPresetCine.isEnabled = !active
            cbPresetDesq.isEnabled = !active
            for (i in 0 until rgPresetLook.childCount) {
                rgPresetLook.getChildAt(i).isEnabled = !active
            }
            if (active) {
                window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            } else {
                window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            }
        }
    }

    private fun selectedLookPreset(): String = when (rgPresetLook.checkedRadioButtonId) {
        R.id.rbLookFl23 -> "fl23"
        R.id.rbLookFuji -> "fuji"
        else -> "stock"
    }

    private fun loadPresetPrefs() {
        val sp = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        cbPresetShutter.isChecked = sp.getBoolean("shutter", false)
        cbPresetSd.isChecked = sp.getBoolean("sd", false)
        cbPresetCine.isChecked = sp.getBoolean("cine", false)
        cbPresetDesq.isChecked = sp.getBoolean("desq", false)
        when (sp.getString("look", "stock")) {
            "fl23" -> rgPresetLook.check(R.id.rbLookFl23)
            "fuji" -> rgPresetLook.check(R.id.rbLookFuji)
            else -> rgPresetLook.check(R.id.rbLookStock)
        }
    }

    private fun savePresetPrefs() {
        getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit()
            .putBoolean("shutter", cbPresetShutter.isChecked)
            .putBoolean("sd", cbPresetSd.isChecked)
            .putBoolean("cine", cbPresetCine.isChecked)
            .putBoolean("desq", cbPresetDesq.isChecked)
            .putString("look", selectedLookPreset())
            .apply()
    }

    private fun showMenuGuideDialog() {
        val guide = """
            Where to find every Wildcard feature in your Sony a6700:

            1. Wild Shooting
               Shooting (Red) → Shooting Mode → Wild Shooting
               • 4K Open Gate (3:2) — with hot-pixel fix & S&Q auto-guard
               • 3:2 Playback Fix
               • De-Squeeze (1.3x)
               • Cine EI / Quick (then open Shooting → Image Quality/Rec → Log Shooting Setting)

            2. Wild Looks
               Exposure/Color (Pink) → Color/Tone → Wild Looks
               • Live switch between Stock, FL2/FL3, Fujifilm, and Leica looks
               • Tip: Switch back to Stock before powering off if you want factory looks saved

            3. Wild Setup
               Setup (Yellow) → Operation Customize → Wild Setup
               • SD Speed Bypass
               • Power-Off Shutter (then Setup → Setup Option → Anti-dust Function → Shutter When Pwr OFF)
               • 5GHz Wi-Fi

            How to remove Wildcard cleanly:
            Tap "Remove / Stock" to restore 100% factory Creative Look tables, power the camera OFF normally once, then pull the battery for 10 seconds. All your custom settings stay untouched!
        """.trimIndent()
        AlertDialog.Builder(this)
            .setTitle("Wildcard a6700 Menu Guide")
            .setMessage(guide)
            .setPositiveButton("Got it", null)
            .show()
    }

    private fun confirmRestoreStock() {
        if (busy) return
        AlertDialog.Builder(this)
            .setTitle("Remove Wildcard / Restore Stock")
            .setMessage(
                "This restores your camera's Creative Look tables to 100% exact Sony factory stock.\n\n" +
                    "After it finishes:\n" +
                    "1. Unplug USB and turn camera OFF normally once (saves clean stock looks).\n" +
                    "2. Pull the battery for 10 seconds to clear all RAM modules.\n\n" +
                    "Your personal camera settings and custom buttons stay untouched."
            )
            .setPositiveButton("Restore Now") { _, _ -> runRestoreLooks() }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private suspend fun requestUsbPermissionAwait(device: UsbDevice): Boolean {
        if (usbManager.hasPermission(device)) return true
        val deferred = CompletableDeferred<Boolean>()
        withContext(Dispatchers.Main) {
            pendingPermDeviceId = device.deviceId
            pendingPermDeferred = deferred
            val intent = Intent(ACTION_USB_PERMISSION).setPackage(packageName)
            val flags = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE
            } else {
                PendingIntent.FLAG_UPDATE_CURRENT
            }
            val pi = PendingIntent.getBroadcast(this@MainActivity, device.deviceId, intent, flags)
            usbManager.requestPermission(device, pi)
        }
        return withTimeoutOrNull(35_000L) { deferred.await() } ?: false
    }

    private fun loadVerifiedPayload(fileName: String, manifestMap: Map<String, String>): VerifiedPayload {
        val bytes = assets.open("payloads/$fileName").use { it.readBytes() }
        val expectedSha = manifestMap[fileName]
            ?: throw IllegalStateException("$fileName missing from bundled manifest.json")
        return ElfVerifier.verify(fileName, bytes, expectedSha)
    }

    private fun loadManifestMap(): Map<String, String> {
        val txt = assets.open("payloads/manifest.json").bufferedReader(Charsets.UTF_8).use { it.readText() }
        return ElfVerifier.parseManifestSha256(txt)
    }

    private fun runOfflineSelfTest() {
        if (busy) return
        setBusy(true)
        lifecycleScope.launch(Dispatchers.IO) {
            try {
                appendLog("\n=== OFFLINE SELF-TEST (0 USB CALLS) ===")
                val manifest = loadManifestMap()
                val allBundled = listOf(
                    PAYLOAD_LOOKS, PAYLOAD_MENUS, PAYLOAD_RESTORE,
                    PAYLOAD_SHUTTER, PAYLOAD_SD, PAYLOAD_CINE,
                    PAYLOAD_DESQ, PAYLOAD_FL23, PAYLOAD_FUJI,
                )
                for (fn in allBundled) {
                    val v = loadVerifiedPayload(fn, manifest)
                    appendLog("[OK] ${v.name}: ${v.bytes.size} B, DT_INIT=0x${v.dtInit.toString(16)}, DT_NEEDED=0, sha256=${v.sha256.take(16)}...")
                }
                val h = SonySenserCrypto.sha1Faulty("test".toByteArray(Charsets.US_ASCII))
                appendLog("[OK] Senser crypto ready (sha1Faulty=${h.size}B, keys=3x512B SHA1 + 3x512B SHA256)")
                appendLog("=== SELF-TEST PASSED ===")
            } catch (e: Exception) {
                appendLog("[ERROR] Self-test failed: ${e.message}")
            } finally {
                setBusy(false)
            }
        }
    }

    private fun runLoadWildcard() {
        if (busy) return
        val wantShutter = cbPresetShutter.isChecked
        val wantSd = cbPresetSd.isChecked
        val wantCine = cbPresetCine.isChecked
        val wantDesq = cbPresetDesq.isChecked
        val wantLook = selectedLookPreset()

        setBusy(true)
        lifecycleScope.launch(Dispatchers.IO) {
            val session = SonyUsbSession(usbManager, ::requestUsbPermissionAwait, ::appendLog)
            try {
                appendLog("\n=== LOADING PROJECT WILDCARD a6700 ===")
                val manifest = loadManifestMap()
                val stepSpecs = mutableListOf<Pair<String, String>>()
                stepSpecs.add("Wild Looks Pack (Stock / FL2-FL3 / Fujifilm / Leica)" to PAYLOAD_LOOKS)
                if (wantLook == "fl23") stepSpecs.add("Preset: FL2 / FL3 Creative Looks" to PAYLOAD_FL23)
                else if (wantLook == "fuji") stepSpecs.add("Preset: Fujifilm 8-Sim Creative Looks" to PAYLOAD_FUJI)
                if (wantShutter) stepSpecs.add("Preset: Power-Off Shutter Curtain" to PAYLOAD_SHUTTER)
                if (wantSd) stepSpecs.add("Preset: SD Card Speed Bypass" to PAYLOAD_SD)
                if (wantCine) stepSpecs.add("Preset: Cine EI / Quick" to PAYLOAD_CINE)
                if (wantDesq) stepSpecs.add("Preset: 1.3x Anamorphic De-Squeeze" to PAYLOAD_DESQ)
                stepSpecs.add("Native Wild Shooting + Wild Looks + Wild Setup Menus" to PAYLOAD_MENUS)

                val steps = stepSpecs.map { (title, fn) -> title to loadVerifiedPayload(fn, manifest) }
                appendLog("[PREFLIGHT] Verified ${steps.size} payload(s) offline via SHA-256 + ELF checks")

                session.connect()
                session.checkEmptyPreflight()

                for ((idx, pair) in steps.withIndex()) {
                    val (title, payload) = pair
                    appendLog("\n--- [STEP ${idx + 1}/${steps.size}] $title ---")
                    val report = session.runModule(payload)
                    appendLog(report.trim())
                    printRecoveryHints(report)
                    val ok = report.contains("RESULT=APPLY_OK") ||
                        report.contains("RESULT=ALREADY_APPLIED") ||
                        report.contains("RESULT=ALREADY_INSTALLED") ||
                        report.contains("RESULT=NOTHING_TO_DO")
                    if (!ok) {
                        throw RuntimeException("Step ${idx + 1} did not report APPLY_OK / ALREADY_INSTALLED.")
                    }
                }

                appendLog("\n==================================================")
                appendLog("PROJECT WILDCARD a6700 IS LIVE IN CAMERA RAM!")
                appendLog("You can unplug USB now. Open camera menus:")
                appendLog("  1. Shooting -> Shooting Mode -> Wild Shooting")
                appendLog("     (4K Open Gate 3:2 w/ Hot-Pixel Fix & S&Q Guard | Playback | De-Squeeze | Cine EI)")
                appendLog("  2. Exposure/Color -> Color/Tone -> Wild Looks")
                appendLog("     (Stock | FL2 / FL3 | Fujifilm | Leica + Rec WB notes)")
                appendLog("  3. Setup -> Operation Customize -> Wild Setup")
                appendLog("     (SD Speed Bypass | Power-Off Shutter | 5GHz Wi-Fi)")
                appendLog("==================================================")
            } catch (e: Exception) {
                appendLog("[ERROR] ${e.message}")
            } finally {
                session.close()
                setBusy(false)
                runOnUiThread { refreshUsbStatus() }
            }
        }
    }

    private fun runRestoreLooks() {
        if (busy) return
        setBusy(true)
        lifecycleScope.launch(Dispatchers.IO) {
            val session = SonyUsbSession(usbManager, ::requestUsbPermissionAwait, ::appendLog)
            try {
                appendLog("\n=== RESTORING FACTORY STOCK CREATIVE LOOKS ===")
                val manifest = loadManifestMap()
                val restore = loadVerifiedPayload(PAYLOAD_RESTORE, manifest)
                session.connect()
                session.checkEmptyPreflight()
                val report = session.runModule(restore)
                appendLog(report.trim())
                appendLog("[OK] Creative Looks restored to 100% factory stock. Power OFF normally once.")
            } catch (e: Exception) {
                appendLog("[ERROR] ${e.message}")
            } finally {
                session.close()
                setBusy(false)
                runOnUiThread { refreshUsbStatus() }
            }
        }
    }

    private fun runCleanScratch() {
        if (busy) return
        setBusy(true)
        lifecycleScope.launch(Dispatchers.IO) {
            val session = SonyUsbSession(usbManager, ::requestUsbPermissionAwait, ::appendLog)
            try {
                appendLog("\n=== CLEANING /tmp/jiritsu/ SCRATCH FILES ===")
                session.connect()
                session.cleanupScratch()
                appendLog("[OK] /tmp/jiritsu/ is clean.")
            } catch (e: Exception) {
                appendLog("[ERROR] ${e.message}")
            } finally {
                session.close()
                setBusy(false)
                runOnUiThread { refreshUsbStatus() }
            }
        }
    }

    private fun printRecoveryHints(report: String) {
        if (report.contains("dmm_57f_already_divided") || report.contains("sizetbl_guards_uninitialized")) {
            appendLog(
                "[HINT] Camera was in Movie mode before plugging USB.\n" +
                    "       Turn camera OFF -> pull battery 10s -> leave Mode Dial on Photo/Stills ->\n" +
                    "       turn ON -> plug USB-OTG (MSC) -> tap Load again."
            )
        }
    }
}
