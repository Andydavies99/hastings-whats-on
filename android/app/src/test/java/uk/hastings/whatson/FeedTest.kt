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

    private fun found(query: String) = feed.search(query, day).values.flatten().map { it.title }

    @Test fun searchFindsTitleVenueAndCategory() {
        assertEquals(listOf("Late"), found(" Quizzes "))
        assertEquals(listOf("Early"), found("early theatre"))
        assertEquals(listOf("Early", "Late", "All day", "Tomorrow"), found("v"))
        assertEquals(emptyList<String>(), found("arly")) // only from the start of a word
        assertEquals(emptyList<String>(), found("  "))
    }

    @Test fun searchCoversTheWidgetsFourteenDays() {
        assertEquals(emptyList<String>(), feed.search("early", day.plusDays(1)).values.flatten())
        assertEquals(emptyList<String>(), feed.search("tomorrow", day.minusDays(13)).values.flatten())
        assertEquals(setOf(day.plusDays(1)), feed.search("tomorrow", day.minusDays(12)).keys)
    }

    @Test fun searchIgnoresAccentsAndApostrophes() =
        assertEquals(listOf("noahs", "goat", "cafe"), wordsOf("Noah’s Goat – CAFÉ"))

    @Test fun readsVersionFromReleaseLink() {
        assertEquals(12, Updates.versionIn("https://github.com/a/b/releases/tag/v1.0.12"))
        assertNull(Updates.versionIn("https://github.com/a/b/releases"))
        assertNull(Updates.versionIn(null))
    }

    @Test fun readsTheRealFileAndKnowsEveryCategory() {
        val real = Feed.parse(File("../../data/events.json").readText())
        assertTrue(real.events.size > 50)
        assertEquals(emptySet<String>(), real.events.flatMap { it.categories }.filter { Category.of(it) == null }.toSet())
    }
}
