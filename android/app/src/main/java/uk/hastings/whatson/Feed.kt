package uk.hastings.whatson

import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

val LONDON: ZoneId = ZoneId.of("Europe/London")
const val DAYS_SHOWN = 14L
private val DAY_LABEL = DateTimeFormatter.ofPattern("EEE d MMM", Locale.UK)

fun LocalDate.label(): String = format(DAY_LABEL)

data class Event(
    val title: String,
    val day: LocalDate,
    val time: LocalTime?, // null when the source gives no time
    val venue: String,
    val categories: List<String>,
    val price: String?,
    val url: String?,
    val verified: Boolean,
)

data class Feed(val updated: LocalDate, val events: List<Event>) {
    /** One day's events under the current filters: timed first in order, untimed last. */
    fun on(day: LocalDate, filters: Filters): List<Event> = events
        .filter { it.day == day && filters.shows(it) }
        .sortedWith(compareBy<Event, LocalTime?>(nullsLast()) { it.time }.thenBy { it.title })

    companion object {
        /** Throws if the text is not a usable feed, so a bad download never replaces a good one. */
        fun parse(json: String): Feed {
            val root = JSONObject(json)
            val rows = root.getJSONArray("events")
            val events = (0 until rows.length()).mapNotNull { i ->
                runCatching { event(rows.getJSONObject(i)) }.getOrNull()
            }
            require(events.isNotEmpty()) { "feed has no events" }
            val updated = Instant.parse(root.getString("generated_at")).atZone(LONDON).toLocalDate()
            return Feed(updated, events)
        }

        private fun event(o: JSONObject): Event {
            val start = o.getString("start")
            val timed = start.length > 10
            val tags = o.getJSONArray("categories")
            return Event(
                title = o.getString("title"),
                day = if (timed) LocalDateTime.parse(start).toLocalDate() else LocalDate.parse(start),
                time = if (timed) LocalDateTime.parse(start).toLocalTime() else null,
                venue = o.optString("venue"),
                categories = (0 until tags.length()).map(tags::getString),
                price = o.text("price"),
                url = o.text("url")?.takeIf { it.startsWith("https://") || it.startsWith("http://") },
                verified = o.optBoolean("verified", true),
            )
        }

        private fun JSONObject.text(key: String): String? =
            if (isNull(key)) null else optString(key).ifBlank { null }
    }
}

data class Filters(val hidden: Set<String> = emptySet(), val showUnverified: Boolean = true) {
    /** An event with several categories shows while any one of them is switched on. */
    fun shows(e: Event): Boolean =
        (showUnverified || e.verified) && (e.categories.isEmpty() || e.categories.any { it !in hidden })

    fun tagFor(e: Event): Category? =
        (e.categories.firstOrNull { it !in hidden } ?: e.categories.firstOrNull())?.let(Category::of)
}

/** Keeps the chosen day inside today .. today+13, so yesterday's choice falls back to today. */
fun clampDay(chosen: LocalDate?, today: LocalDate): LocalDate =
    (chosen ?: today).coerceIn(today, today.plusDays(DAYS_SHOWN - 1))
