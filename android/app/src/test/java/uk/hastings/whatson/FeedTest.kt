package uk.hastings.whatson

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.time.LocalDate

class FeedTest {
    private val day = LocalDate.of(2026, 12, 23)
    private fun row(title: String, start: String, cats: String, verified: Boolean = true, url: String = "https://x.test") =
        """{"title":"$title","start":"$start","venue":"V","categories":[$cats],"price":null,"url":"$url","verified":$verified}"""

    private val feed = Feed.parse(
        """{"generated_at":"2026-12-23T06:00:00Z","events":[
        ${row("All day", "2026-12-23", "\"fun\"")},
        ${row("Late", "2026-12-23T20:00:00", "\"pub-quiz\"", verified = false)},
        ${row("Early", "2026-12-23T09:00:00", "\"family-festive\",\"theatre\"", url = "javascript:x")},
        ${row("Tomorrow", "2026-12-24T09:00:00", "\"dance\"")},
        {"title":"broken"}]}""",
    )

    @Test fun sortsByTimeWithUntimedLast() =
        assertEquals(listOf("Early", "Late", "All day"), feed.on(day, Filters()).map { it.title })

    @Test fun hidesOnlyWhenEveryCategoryIsOff() {
        assertTrue(feed.on(day, Filters(setOf("theatre"))).any { it.title == "Early" })
        assertTrue(feed.on(day, Filters(setOf("theatre", "family-festive"))).none { it.title == "Early" })
    }

    @Test fun tagSkipsHiddenCategory() =
        assertEquals(Category.THEATRE, Filters(setOf("family-festive")).tagFor(feed.on(day, Filters())[0]))

    @Test fun unverifiedToggle() =
        assertTrue(feed.on(day, Filters(showUnverified = false)).none { it.title == "Late" })

    @Test fun rejectsUnsafeLinksAndBadFeeds() {
        assertNull(feed.on(day, Filters())[0].url)
        assertThrows(Exception::class.java) { Feed.parse("<html>404</html>") }
        assertThrows(Exception::class.java) { Feed.parse("""{"generated_at":"2026-12-23T06:00:00Z","events":[]}""") }
    }

    @Test fun dayStaysWithinFourteenDays() {
        assertEquals(day, clampDay(null, day))
        assertEquals(day, clampDay(day.minusDays(1), day))
        assertEquals(day.plusDays(13), clampDay(day.plusDays(20), day))
    }

    @Test fun readsTheRealFileAndKnowsEveryCategory() {
        val real = Feed.parse(File("../../data/events.json").readText())
        assertTrue(real.events.size > 50)
        assertEquals(emptySet<String>(), real.events.flatMap { it.categories }.filter { Category.of(it) == null }.toSet())
    }
}
