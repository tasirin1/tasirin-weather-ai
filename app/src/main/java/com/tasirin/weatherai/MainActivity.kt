package com.tasirin.weatherai

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.location.LocationManager
import android.os.Bundle
import android.view.View
import android.widget.*
import org.json.JSONObject
import java.io.File
import java.net.URL
import java.text.SimpleDateFormat
import java.util.*
import kotlin.math.exp
import kotlin.math.max

data class Hour(val time: String, val pop: Double?, val mm: Double?, val temp: Double?,
    val hum: Double?, val pressure: Double?, val cape: Double?, val feels: Double?,
    val gust: Double?, var modelPct: Double? = null)

class ChartView(ctx: Context) : View(ctx) {
    var hours: List<Hour> = emptyList()
    private val p = Paint(Paint.ANTI_ALIAS_FLAG)
    override fun onDraw(c: Canvas) {
        super.onDraw(c)
        c.drawColor(Color.WHITE)
        if (hours.isEmpty()) { p.color = Color.GRAY; p.textSize = 42f; c.drawText("No data yet — tap Refresh", 30f, 80f, p); return }
        val data = hours.take(24)
        val w = width.toFloat(); val h = height.toFloat()
        val bw = w / data.size
        // Legend lives in its own strip above the plot area so bar
        // percent labels can never paint over it.
        val plotTop = 80f; val plotBottom = h - 60f; val plotH = plotBottom - plotTop
        p.textAlign = Paint.Align.LEFT; p.textSize = 30f
        p.color = Color.rgb(33, 150, 243); c.drawText("■ Open-Meteo", 16f, 42f, p)
        p.color = Color.rgb(255, 140, 0); p.textAlign = Paint.Align.RIGHT
        c.drawText("■ Model v1", w - 16f, 42f, p)
        p.textAlign = Paint.Align.LEFT
        // grid 0/50/100
        p.color = Color.LTGRAY; p.strokeWidth = 2f
        for (g in listOf(0f, .5f, 1f)) c.drawLine(0f, plotBottom - g * plotH, w, plotBottom - g * plotH, p)
        data.forEachIndexed { i, hr ->
            val raw = ((hr.pop ?: 0.0) / 100.0).coerceIn(0.0, 1.0)
            val mod = ((hr.modelPct ?: 0.0) / 100.0).coerceIn(0.0, 1.0)
            // raw Open-Meteo bar (blue), model bar (orange, narrower, in front)
            p.color = Color.rgb(33, 150, 243)
            c.drawRect(i * bw + 2, (plotBottom - raw * plotH).toFloat(), (i + 1) * bw - 2, plotBottom, p)
            p.color = Color.rgb(255, 140, 0)
            c.drawRect(i * bw + bw * .3f, (plotBottom - mod * plotH).toFloat(), i * bw + bw * .7f, plotBottom, p)
            if (i % 3 == 0) {
                p.color = Color.DKGRAY; p.textSize = 28f
                c.drawText(hr.time.substringAfter('T').take(5), i * bw + 2, h - 15, p)
                // Percent label above the bar, clamped below the legend strip.
                val labelY = max(plotTop + 30f, (plotBottom - raw * plotH - 10).toFloat())
                c.drawText("${(hr.pop ?: 0.0).toInt()}%", i * bw + 2, labelY, p)
            }
        }
    }
}

class MainActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var chart: ChartView
    private lateinit var calendar: TextView
    private lateinit var latInput: EditText
    private lateinit var lonInput: EditText
    private var lat = -6.18; private var lon = 107.38
    private var fetchedAt = 0L

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val prefs = getSharedPreferences("weather", MODE_PRIVATE)
        lat = prefs.getFloat("lat", -6.18f).toDouble(); lon = prefs.getFloat("lon", 107.38f).toDouble()
        fetchedAt = prefs.getLong("fetchedAt", 0)

        val root = ScrollView(this)
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(32, 32, 32, 32) }
        root.addView(col)
        col.addView(TextView(this).apply { text = "Tasirin Weather AI"; textSize = 26f })
        col.addView(TextView(this).apply {
            text = "Model v1 is EXPERIMENTAL — trained on only 6 rain labels, accuracy 0.861 vs 0.948 always-dry baseline. Not a verdict yet."
            textSize = 14f; setTextColor(Color.rgb(180, 80, 0))
        })
        status = TextView(this).apply { textSize = 16f }; col.addView(status)
        chart = ChartView(this); chart.layoutParams = LinearLayout.LayoutParams(-1, 700); col.addView(chart)
        calendar = TextView(this).apply { textSize = 16f; typeface = android.graphics.Typeface.MONOSPACE }; col.addView(calendar)

        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        latInput = EditText(this).apply { hint = "lat"; setText(fmtCoord(lat)); isSingleLine = true; layoutParams = LinearLayout.LayoutParams(0, -2, 1f) }
        lonInput = EditText(this).apply { hint = "lon"; setText(fmtCoord(lon)); isSingleLine = true; layoutParams = LinearLayout.LayoutParams(0, -2, 1f) }
        row.addView(latInput); row.addView(lonInput); col.addView(row)

        col.addView(Button(this).apply { text = "Use my location"; setOnClickListener { useLocation() } })
        col.addView(Button(this).apply { text = "Refresh forecast"; setOnClickListener {
            lat = latInput.text.toString().toDoubleOrNull() ?: lat
            lon = lonInput.text.toString().toDoubleOrNull() ?: lon
            saveLoc(); refresh()
        } })

        col.addView(TextView(this).apply { text = "Observation now (local truth wins):"; textSize = 18f })
        for (conds in listOf(listOf("Cerah", "Mendung", "Gerimis"), listOf("Hujan", "Hujan+petir"))) {
            val obsRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            for (cond in conds) {
                obsRow.addView(Button(this).apply {
                    text = cond; textSize = 14f; isSingleLine = true
                    minWidth = 0; minimumWidth = 0
                    setPadding(8, 8, 8, 8)
                    layoutParams = LinearLayout.LayoutParams(0, -2, 1f)
                    setOnClickListener { saveObservation(cond) }
                })
            }
            col.addView(obsRow)
        }
        col.addView(Button(this).apply { text = "Export observations CSV"; setOnClickListener { exportCsv() } })
        setContentView(root)
        updateStatus("Ready")
        // restore cache
        prefs.getString("cache", null)?.let { parseAndShow(it, cached = true) }
    }

    private fun fmtCoord(v: Double) = String.format(Locale.US, "%.4f", v)

    private fun saveLoc() = getSharedPreferences("weather", MODE_PRIVATE).edit()
        .putFloat("lat", lat.toFloat()).putFloat("lon", lon.toFloat()).apply()

    private fun useLocation() {
        if (checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.ACCESS_COARSE_LOCATION, Manifest.permission.ACCESS_FINE_LOCATION), 1); return
        }
        val lm = getSystemService(LocationManager::class.java)
        val loc = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
            .firstNotNullOfOrNull { runCatching { lm.getLastKnownLocation(it) }.getOrNull() }
        if (loc != null) {
            lat = loc.latitude; lon = loc.longitude
            latInput.setText(fmtCoord(lat)); lonInput.setText(fmtCoord(lon)); saveLoc(); refresh()
        } else updateStatus("No location fix — enter lat/lon manually")
    }

    private fun updateStatus(msg: String) {
        val stale = fetchedAt == 0L || System.currentTimeMillis() - fetchedAt > 2 * 3600_000L
        val whenStr = if (fetchedAt == 0L) "never" else SimpleDateFormat("dd MMM HH:mm", Locale.US).format(Date(fetchedAt))
        status.text = "$msg\nLat ${fmtCoord(lat)}, Lon ${fmtCoord(lon)} · fetched $whenStr" + if (stale) " · BASI/STALE (>2h)" else ""
        status.setTextColor(if (stale) Color.RED else Color.DKGRAY)
    }

    private fun refresh() {
        updateStatus("Fetching Open-Meteo…")
        Thread {
            try {
                val url = "https://api.open-meteo.com/v1/forecast?latitude=$lat&longitude=$lon" +
                    "&hourly=precipitation_probability,precipitation,temperature_2m,apparent_temperature,relative_humidity_2m,surface_pressure,cape,wind_gusts_10m" +
                    "&daily=precipitation_probability_max,precipitation_sum,temperature_2m_max,temperature_2m_min" +
                    "&forecast_days=7&timezone=auto"
                val text = URL(url).readText()
                fetchedAt = System.currentTimeMillis()
                getSharedPreferences("weather", MODE_PRIVATE).edit()
                    .putString("cache", text).putLong("fetchedAt", fetchedAt).apply()
                runOnUiThread { parseAndShow(text, cached = false); updateStatus("Updated") }
            } catch (e: Exception) {
                runOnUiThread { updateStatus("Fetch failed: ${e.message} — showing cache as BASI") }
            }
        }.start()
    }

    private fun arr(o: JSONObject, key: String) = o.optJSONArray(key)
    private fun num(a: org.json.JSONArray?, i: Int): Double? =
        if (a == null || a.isNull(i)) null else a.optDouble(i).takeIf { !it.isNaN() }

    private fun parseAndShow(text: String, cached: Boolean) {
        try {
            val root = JSONObject(text); val h = root.getJSONObject("hourly")
            val times = h.getJSONArray("time")
            val nowHour = SimpleDateFormat("yyyy-MM-dd'T'HH", Locale.US).format(Date())
            val hours = mutableListOf<Hour>()
            for (i in 0 until times.length()) {
                val t = times.getString(i)
                if (t < nowHour) continue
                hours += Hour(t, num(arr(h, "precipitation_probability"), i),
                    num(arr(h, "precipitation"), i), num(arr(h, "temperature_2m"), i),
                    num(arr(h, "relative_humidity_2m"), i), num(arr(h, "surface_pressure"), i),
                    num(arr(h, "cape"), i), num(arr(h, "apparent_temperature"), i),
                    num(arr(h, "wind_gusts_10m"), i))
                if (hours.size >= 48) break
            }
            applyModel(hours)
            chart.hours = hours; chart.invalidate()
            // 7-day calendar
            val d = root.optJSONObject("daily")
            val sb = StringBuilder("7 days (max rain % / mm / hi-lo °C)\n")
            if (d != null) {
                val dt = d.getJSONArray("time")
                for (i in 0 until dt.length()) {
                    sb.append("${dt.getString(i)}  ${num(arr(d, "precipitation_probability_max"), i)?.toInt() ?: "-"}%  " +
                        "${num(arr(d, "precipitation_sum"), i) ?: "-"}mm  " +
                        "${num(arr(d, "temperature_2m_max"), i)?.toInt() ?: "-"}°/${num(arr(d, "temperature_2m_min"), i)?.toInt() ?: "-"}°\n")
                }
            }
            calendar.text = sb.toString()
            if (cached) updateStatus("Cached forecast")
        } catch (e: Exception) { updateStatus("Parse error: ${e.message}") }
    }

    // Model v1: p = sigmoid(bias + sum(w_i*(impute(x_i)-mean_i)/std_i))
    // Only hour/pop_open_meteo/mm_open_meteo/gust/feels/cape are available from
    // Open-Meteo here; other features use their training medians (imputed).
    private fun applyModel(hours: List<Hour>) {
        try {
            val m = JSONObject(assets.open("model-v1.json").bufferedReader().readText())
            val feats = m.getJSONArray("features"); val med = m.getJSONArray("impute_median")
            val mean = m.getJSONArray("mean"); val std = m.getJSONArray("std")
            val w = m.getJSONArray("weights"); val bias = m.getDouble("bias")
            for (hr in hours) {
                val vals = mapOf(
                    "hour" to hr.time.substringAfter('T').take(2).toDoubleOrNull(),
                    "pop_open_meteo" to hr.pop, "mm_open_meteo" to hr.mm,
                    "gust_kmh" to hr.gust, "feels_c" to hr.feels, "cape" to hr.cape,
                    "stale" to if (System.currentTimeMillis() - fetchedAt > 2 * 3600_000L) 1.0 else 0.0)
                var z = bias
                for (i in 0 until feats.length()) {
                    val x = vals[feats.getString(i)] ?: med.getDouble(i)
                    z += w.getDouble(i) * (x - mean.getDouble(i)) / max(std.getDouble(i), 1e-9)
                }
                hr.modelPct = 100.0 / (1.0 + exp(-z))
            }
        } catch (e: Exception) { /* model optional; raw forecast still shows */ }
    }

    private fun obsFile() = File(filesDir, "observations.csv")
    private fun saveObservation(cond: String) {
        val f = obsFile()
        if (!f.exists()) f.writeText("timestamp,lat,lon,condition,rain,lightning\n")
        val ts = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssZ", Locale.US).format(Date())
        val rain = if (cond.startsWith("Hujan") || cond == "Gerimis") 1 else 0
        val lightning = if (cond.contains("petir")) 1 else 0
        f.appendText("$ts,$lat,$lon,$cond,$rain,$lightning\n")
        Toast.makeText(this, "Saved: $cond", Toast.LENGTH_SHORT).show()
        updateStatus("Observation saved: $cond (local truth)")
    }

    private fun exportCsv() {
        val f = obsFile()
        if (!f.exists()) { Toast.makeText(this, "No observations yet", Toast.LENGTH_SHORT).show(); return }
        val intent = Intent(Intent.ACTION_SEND).apply {
            type = "text/csv"
            putExtra(Intent.EXTRA_SUBJECT, "tasirin-weather-ai observations")
            putExtra(Intent.EXTRA_TEXT, f.readText())
        }
        startActivity(Intent.createChooser(intent, "Export observations CSV"))
    }
}
