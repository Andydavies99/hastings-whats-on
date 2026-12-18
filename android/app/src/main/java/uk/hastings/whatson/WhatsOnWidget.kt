package uk.hastings.whatson

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.glance.ColorFilter
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.Image
import androidx.glance.ImageProvider
import androidx.glance.LocalContext
import androidx.glance.action.ActionParameters
import androidx.glance.action.actionParametersOf
import androidx.glance.action.actionStartActivity
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.action.ActionCallback
import androidx.glance.appwidget.action.actionRunCallback
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.lazy.LazyColumn
import androidx.glance.appwidget.lazy.items
import androidx.glance.appwidget.provideContent
import androidx.glance.appwidget.state.updateAppWidgetState
import androidx.glance.background
import androidx.glance.currentState
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.Column
import androidx.glance.layout.Row
import androidx.glance.layout.Spacer
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.padding
import androidx.glance.layout.size
import androidx.glance.layout.width
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextAlign
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import kotlinx.coroutines.flow.first
import java.time.LocalDate

private val BRIGHT = ColorProvider(Color(0xFFF1F4F8))
private val SOFT = ColorProvider(Color(0xFFA3AEBC))
private val FAINT = ColorProvider(Color(0xFF4A5462))
private val ACCENT = ColorProvider(Color(0xFFF2B84B))
private val INK = ColorProvider(Color(0xFF12171E))

private val DAY = stringPreferencesKey("day")
private val STEP = ActionParameters.Key<Int>("step")

private fun Preferences.day(): LocalDate =
    clampDay(this[DAY]?.let(LocalDate::parse), LocalDate.now(LONDON))

class WhatsOnWidget : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        FeedStore.load(context)
        val initial = Settings.flow(context).first()
        val initialUpdate = Updates.available(context).first()
        provideContent {
            // Flows, so a widget that is already on screen picks up new data and filters.
            val feed by FeedStore.feed.collectAsState()
            val filters by Settings.flow(context).collectAsState(initial)
            val update by Updates.available(context).collectAsState(initialUpdate)
            Content(feed, filters, currentState<Preferences>().day(), update)
        }
    }
}

@Composable
private fun Content(feed: Feed?, filters: Filters, day: LocalDate, update: Boolean) {
    val today = LocalDate.now(LONDON)
    Column(
        GlanceModifier.fillMaxSize().background(ImageProvider(R.drawable.widget_bg))
            .padding(horizontal = 12.dp, vertical = 6.dp),
    ) {
        Row(GlanceModifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(
                LocalContext.current.getString(R.string.app_name),
                GlanceModifier.defaultWeight().padding(start = 4.dp),
                TextStyle(ACCENT, 15.sp, FontWeight.Bold),
                maxLines = 1,
            )
            Icon(R.drawable.ic_search, "Search events", BRIGHT,
                GlanceModifier.clickable(actionStartActivity<SearchActivity>()))
        }
        Row(GlanceModifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Arrow(R.drawable.ic_prev, "Previous day", -1, day > today)
            Text(
                if (day == today) "Today, ${day.label()}" else day.label(),
                GlanceModifier.defaultWeight(),
                TextStyle(BRIGHT, 18.sp, FontWeight.Bold, textAlign = TextAlign.Center),
                maxLines = 1,
            )
            Arrow(R.drawable.ic_next, "Next day", 1, day < today.plusDays(DAYS_SHOWN - 1))
        }
        Box(GlanceModifier.fillMaxWidth().defaultWeight(), Alignment.Center) {
            val events = feed?.on(day, filters)
            when {
                events == null -> Message("Fetching events. Connect to the internet if this stays.")
                events.isEmpty() && feed.events.none { it.day == day } -> Message("Nothing listed for this day.")
                events.isEmpty() -> Message("Nothing matches your filters on this day.")
                else -> LazyColumn(GlanceModifier.fillMaxSize()) {
                    items(events) { EventRow(it, filters.tagFor(it)) }
                }
            }
        }
        if (update) {
            Text(
                "Update available · tap to download",
                GlanceModifier.fillMaxWidth().padding(horizontal = 4.dp, vertical = 10.dp)
                    .clickable(openLink(Updates.DOWNLOAD_URL)),
                TextStyle(ACCENT, 14.sp, FontWeight.Medium),
                maxLines = 1,
            )
        }
        Row(GlanceModifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(
                feed?.let { "Updated ${it.updated.label()}" } ?: "Not updated yet",
                GlanceModifier.defaultWeight().padding(start = 4.dp),
                TextStyle(SOFT, 12.sp),
                maxLines = 1,
            )
            Icon(R.drawable.ic_refresh, "Refresh", SOFT,
                GlanceModifier.clickable(actionRunCallback<RefreshAction>()))
            Icon(R.drawable.ic_settings, "Filters and settings", SOFT,
                GlanceModifier.clickable(actionStartActivity<SettingsActivity>()))
        }
    }
}

@Composable
private fun Arrow(icon: Int, label: String, step: Int, enabled: Boolean) = Icon(
    icon, label, if (enabled) BRIGHT else FAINT,
    if (enabled) {
        GlanceModifier.clickable(actionRunCallback<StepAction>(actionParametersOf(STEP to step)))
    } else {
        GlanceModifier
    },
)

/** A 24dp icon in a 44dp touch target. */
@Composable
private fun Icon(icon: Int, label: String, tint: ColorProvider, modifier: GlanceModifier) {
    Box(modifier.size(44.dp), Alignment.Center) {
        Image(ImageProvider(icon), label, GlanceModifier.size(24.dp), colorFilter = ColorFilter.tint(tint))
    }
}

@Composable
private fun Message(text: String) =
    Text(text, GlanceModifier.padding(16.dp), TextStyle(SOFT, 14.sp, textAlign = TextAlign.Center))

private fun openLink(url: String) =
    actionStartActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))

@Composable
private fun EventRow(event: Event, category: Category?) {
    val open = event.url?.let(::openLink)
    val base = GlanceModifier.fillMaxWidth().padding(horizontal = 4.dp, vertical = 7.dp)
    Row(if (open != null) base.clickable(open) else base, verticalAlignment = Alignment.CenterVertically) {
        Text(
            event.time?.toString() ?: "–",
            GlanceModifier.width(46.dp),
            TextStyle(BRIGHT, 14.sp, FontWeight.Medium),
            maxLines = 1,
        )
        Column(GlanceModifier.defaultWeight()) {
            Text(event.title, style = TextStyle(BRIGHT, 14.sp, FontWeight.Medium), maxLines = 2)
            if (event.details.isNotEmpty()) {
                Text(event.details, style = TextStyle(SOFT, 12.sp), maxLines = 1)
            }
        }
        if (category != null) {
            Spacer(GlanceModifier.width(8.dp))
            Box(
                GlanceModifier.background(
                    ImageProvider(R.drawable.tag_bg),
                    colorFilter = ColorFilter.tint(ColorProvider(Color(category.group.color))),
                ).padding(horizontal = 6.dp, vertical = 2.dp),
            ) {
                Text(category.tag, style = TextStyle(INK, 11.sp, FontWeight.Medium), maxLines = 1)
            }
        }
    }
}

class StepAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        updateAppWidgetState(context, glanceId) {
            val next = it.day().plusDays((parameters[STEP] ?: 0).toLong())
            it[DAY] = clampDay(next, LocalDate.now(LONDON)).toString()
        }
        WhatsOnWidget().update(context, glanceId)
    }
}

class RefreshAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        FetchWorker.now(context)
    }
}

class WhatsOnReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = WhatsOnWidget()

    override fun onEnabled(context: Context) {
        super.onEnabled(context)
        FetchWorker.now(context)
    }
}
