package uk.hastings.whatson

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import java.time.LocalDate

/** Search across the widget's 14 days. Widgets cannot take typing, so this is a screen of its own. */
class SearchActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val bars = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT)
        enableEdgeToEdge(bars, bars)
        setContent {
            MaterialTheme(Scheme) {
                Surface(Modifier.fillMaxSize()) {
                    val feed by FeedStore.feed.collectAsState()
                    LaunchedEffect(Unit) { FeedStore.load(applicationContext) }
                    SearchScreen(feed, ::open)
                }
            }
        }
    }

    private fun open(url: String) {
        // Fails only on a phone with no browser.
        runCatching { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) }
    }
}

@Composable
private fun SearchScreen(feed: Feed?, onOpen: (String) -> Unit) {
    var query by rememberSaveable { mutableStateOf("") }
    val results = remember(feed, query) { feed?.search(query, LocalDate.now(LONDON)).orEmpty() }
    val focus = remember { FocusRequester() }
    val focusManager = LocalFocusManager.current
    LaunchedEffect(Unit) { focus.requestFocus() }

    Column(Modifier.safeDrawingPadding()) {
        OutlinedTextField(
            query, { query = it },
            Modifier.fillMaxWidth().padding(16.dp, 12.dp).focusRequester(focus),
            placeholder = { Text("Search events") },
            leadingIcon = { Icon(painterResource(R.drawable.ic_search), null) },
            trailingIcon = if (query.isEmpty()) null else {
                { IconButton({ query = "" }) { Icon(painterResource(R.drawable.ic_clear), "Clear search") } }
            },
            singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { focusManager.clearFocus() }),
        )
        val count = results.values.sumOf { it.size }
        Text(
            when {
                feed == null -> "No events saved yet. Tap refresh on the widget."
                query.isBlank() -> "Try a title, a venue or a type of event, such as running or quiz."
                count == 0 -> "Nothing in the next 14 days matches “${query.trim()}”."
                else -> "$count ${if (count == 1) "event" else "events"} in the next 14 days"
            },
            Modifier.padding(horizontal = 20.dp),
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            style = MaterialTheme.typography.bodyMedium,
        )
        LazyColumn(Modifier.weight(1f).fillMaxWidth()) {
            results.forEach { (day, events) ->
                item {
                    Text(day.label(), Modifier.padding(20.dp, 20.dp, 20.dp, 4.dp).semantics { heading() },
                        color = MaterialTheme.colorScheme.primary, style = MaterialTheme.typography.titleSmall)
                }
                items(events) { ResultRow(it, onOpen) }
            }
        }
    }
}

@Composable
private fun ResultRow(event: Event, onOpen: (String) -> Unit) {
    val row = Modifier.fillMaxWidth().heightIn(min = 56.dp)
    Row(
        (event.url?.let { url -> row.clickable { onOpen(url) } } ?: row).padding(20.dp, 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(event.time?.toString() ?: "–", Modifier.width(56.dp), style = MaterialTheme.typography.titleSmall)
        Column(Modifier.weight(1f)) {
            Text(event.title, style = MaterialTheme.typography.bodyLarge)
            if (event.details.isNotEmpty()) {
                Text(event.details, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    style = MaterialTheme.typography.bodySmall)
            }
        }
        Filters().tagFor(event)?.let { category ->
            Text(
                category.tag,
                Modifier.padding(start = 12.dp).background(Color(category.group.color), RoundedCornerShape(6.dp))
                    .padding(7.dp, 3.dp),
                color = MaterialTheme.colorScheme.onPrimary,
                style = MaterialTheme.typography.labelSmall,
            )
        }
    }
}
