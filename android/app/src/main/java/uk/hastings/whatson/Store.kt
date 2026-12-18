package uk.hastings.whatson

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringSetPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withContext
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

private val Context.settings by preferencesDataStore("settings")

/** Hidden categories are stored, not shown ones, so a new category starts visible. */
object Settings {
    private val HIDDEN = stringSetPreferencesKey("hidden_categories")
    private val UNVERIFIED = booleanPreferencesKey("show_unverified")

    fun flow(context: Context): Flow<Filters> = context.settings.data.map {
        Filters(it[HIDDEN] ?: emptySet(), it[UNVERIFIED] ?: true)
    }

    suspend fun setVisible(context: Context, keys: Collection<String>, visible: Boolean) {
        context.settings.edit {
            val hidden = it[HIDDEN] ?: emptySet()
            it[HIDDEN] = if (visible) hidden - keys.toSet() else hidden + keys
        }
    }

    suspend fun setShowUnverified(context: Context, show: Boolean) {
        context.settings.edit { it[UNVERIFIED] = show }
    }
}

/** The last good events.json, on disk and in memory. */
object FeedStore {
    private val state = MutableStateFlow<Feed?>(null)
    val feed: StateFlow<Feed?> = state

    private fun file(context: Context) = File(context.filesDir, "events.json")

    suspend fun load(context: Context) = withContext(Dispatchers.IO) {
        if (state.value == null) {
            state.value = runCatching { Feed.parse(file(context).readText()) }.getOrNull()
        }
    }

    suspend fun download(context: Context) = withContext(Dispatchers.IO) {
        val connection = URL(BuildConfig.EVENTS_URL).openConnection() as HttpURLConnection
        val text = try {
            connection.connectTimeout = 20_000
            connection.readTimeout = 30_000
            check(connection.responseCode == 200) { "HTTP ${connection.responseCode}" }
            connection.inputStream.bufferedReader().readText()
        } finally {
            connection.disconnect()
        }
        val feed = Feed.parse(text)
        val next = File(context.filesDir, "events.json.new")
        next.writeText(text)
        check(next.renameTo(file(context))) { "could not save events.json" }
        state.value = feed
    }
}
