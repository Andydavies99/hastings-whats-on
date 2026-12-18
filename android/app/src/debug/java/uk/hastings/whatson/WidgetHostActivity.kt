package uk.hastings.whatson

import android.app.Activity
import android.appwidget.AppWidgetHost
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.os.Bundle
import android.util.SizeF
import android.widget.FrameLayout

/** Debug builds only: hosts the real widget so a test can look at it and tap it. */
class WidgetHostActivity : Activity() {
    private lateinit var host: AppWidgetHost

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        host = AppWidgetHost(this, 1)
        host.deleteHost()
        val manager = AppWidgetManager.getInstance(this)
        val id = host.allocateAppWidgetId()
        check(manager.bindAppWidgetIdIfAllowed(id, ComponentName(this, WhatsOnReceiver::class.java))) {
            "run: adb shell appwidget grantbind --package $packageName"
        }
        val density = resources.displayMetrics.density
        val view = host.createView(applicationContext, id, manager.getAppWidgetInfo(id))
        view.updateAppWidgetSize(Bundle(), listOf(SizeF(340f, 420f)))
        val frame = FrameLayout(this).apply { setBackgroundColor(0xFF5B7C99.toInt()) }
        frame.addView(view, FrameLayout.LayoutParams((340 * density).toInt(), (420 * density).toInt(), android.view.Gravity.CENTER))
        setContentView(frame)
    }

    override fun onStart() { super.onStart(); host.startListening() }
    override fun onStop() { super.onStop(); host.stopListening() }
}
