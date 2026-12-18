package uk.hastings.whatson

import android.content.Intent
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Direction
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.Until
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.time.LocalDate

/** Drives the real widget in a host, against the live events.json. */
@RunWith(AndroidJUnit4::class)
class WidgetTest {
    private val app = InstrumentationRegistry.getInstrumentation().targetContext
    private val device = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation())
    private val today: LocalDate = LocalDate.now(LONDON)
    private val all = Category.entries.map { it.key }

    private fun shot(name: String) {
        device.waitForIdle()
        Thread.sleep(800)
        device.takeScreenshot(File(app.getExternalFilesDir(null), "$name.png"))
    }

    private fun waitFor(text: String) =
        assertNotNull("never saw \"$text\"", device.wait(Until.findObject(By.textContains(text)), 30_000))

    private fun openWidget() {
        app.startActivity(Intent(app, WidgetHostActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK))
        waitFor("Updated ")
    }

    @Before fun setUp() {
        device.executeShellCommand("appwidget grantbind --package ${app.packageName}")
        runBlocking {
            FeedStore.download(app)
            Settings.setVisible(app, all, true)
            Settings.setShowUnverified(app, true)
        }
    }

    @Test fun stepsThroughFourteenDaysAndScrolls() {
        openWidget()
        waitFor("Today, ${today.label()}")
        shot("1-today")
        device.findObject(By.desc("Previous day")).let { it.click() }
        Thread.sleep(1500)
        waitFor("Today, ${today.label()}") // no going back past today
        for (i in 1L..13L) {
            device.findObject(By.desc("Next day")).click()
            waitFor(today.plusDays(i).label())
            if (i == 5L) {
                shot("2-day6")
                val list = device.findObject(By.scrollable(true))
                assertNotNull("list does not scroll", list)
                val before = device.findObjects(By.clazz("android.widget.TextView")).map { it.text }
                list.scroll(Direction.DOWN, 1.5f)
                shot("3-day6-scrolled")
                assertTrue(before != device.findObjects(By.clazz("android.widget.TextView")).map { it.text })
            }
        }
        device.findObject(By.desc("Next day")).click()
        Thread.sleep(1500)
        waitFor(today.plusDays(13).label())
        shot("4-last-day")
    }

    @Test fun filtersHideCategories() {
        runBlocking {
            Settings.setVisible(app, all - "live-music", false)
        }
        openWidget()
        shot("5-music-only")
        val tags = device.findObjects(By.clazz("android.widget.TextView")).mapNotNull { it.text }
            .filter { t -> Category.entries.any { it.tag == t } }.toSet()
        assertEquals(setOf("Music"), tags)
    }

    @Test fun settingsOpenFromTheWidget() {
        openWidget()
        device.findObject(By.desc("Filters and settings")).click()
        waitFor("Show in the widget")
        shot("6-settings")
        device.findObject(By.text("Hide all")).click()
        device.waitForIdle()
        device.pressBack()
        waitFor("Nothing matches your filters")
        shot("7-all-hidden")
    }

    @Test fun searchOpensFromTheWidget() {
        runBlocking { Settings.setVisible(app, all, false) } // search looks past the filters
        openWidget()
        waitFor("What's On Hastings")
        device.findObject(By.desc("Search events")).click()
        val box = device.wait(Until.findObject(By.clazz("android.widget.EditText")), 30_000)
        assertNotNull("no search box", box)
        shot("9-search-empty")
        box.text = " running "
        val count = FeedStore.feed.value!!.search("running", today).values.sumOf { it.size }
        assertTrue("no running events to find", count > 1)
        waitFor("$count events in the next 14 days")
        device.pressEnter()
        shot("10-search-running")
        device.findObject(By.desc("Clear search")).click()
        device.wait(Until.findObject(By.clazz("android.widget.EditText")), 10_000).text = "zzzz"
        waitFor("Nothing in the next 14 days matches")
    }

    @Test fun updateLineShowsOnlyWhenThereIsANewerVersion() {
        assertNotNull("could not read the latest release", runBlocking { Updates.latest() })
        val line = By.textContains("Update available")
        openWidget()
        // The widget's own check on being added may overwrite the first save, so try again.
        val shown = (1..6).any {
            runBlocking { Updates.save(app, BuildConfig.VERSION_CODE + 1) }
            device.wait(Until.hasObject(line), 5_000) == true
        }
        assertTrue("update line never showed", shown)
        shot("11-update")
        runBlocking { Updates.save(app, BuildConfig.VERSION_CODE) }
        assertTrue("update line stayed", device.wait(Until.gone(line), 20_000) == true)
    }

    @Test fun tappingAnEventLeavesForTheBrowser() {
        openWidget()
        val list = device.wait(Until.findObject(By.scrollable(true)), 10_000)
        list.children.first { it.isClickable || it.childCount > 0 }.click()
        assertTrue("still on the widget",
            device.wait(Until.gone(By.desc("Next day")), 20_000))
        shot("8-opened-link")
    }
}
