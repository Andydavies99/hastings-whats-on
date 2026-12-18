package uk.hastings.whatson

import android.content.Context
import android.util.Log
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringSetPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.CancellationException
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

/** Knows whether GitHub has a newer release than the installed app. */
object Updates {
    const val DOWNLOAD_URL = "${BuildConfig.RELEASE_URL}/download/hastings-whats-on.apk"
    private val LATEST = intPreferencesKey("latest_version")

    /** True while a newer version is out. Installing it turns this off by itself. */
    fun available(context: Context): Flow<Boolean> =
        context.settings.data.map { (it[LATEST] ?: 0) > BuildConfig.VERSION_CODE }

    /** Never throws: a failed check must not stop the events arriving. */
    suspend fun check(context: Context) {
        try {
            latest()?.let { save(context, it) }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            Log.w("WhatsOn", "Update check failed", e)
        }
    }

    suspend fun save(context: Context, version: Int) {
        context.settings.edit { it[LATEST] = version }
    }

    /** releases/latest redirects to .../releases/tag/v1.0.N, and N is that build's version code. */
    suspend fun latest(): Int? = withContext(Dispatchers.IO) {
        val connection = URL(BuildConfig.RELEASE_URL).openConnection() as HttpURLConnection
        try {
            connection.instanceFollowRedirects = false
            connection.connectTimeout = 15_000
            connection.readTimeout = 15_000
            versionIn(connection.getHeaderField("Location"))
        } finally {
            connection.disconnect()
        }
    }

    fun versionIn(location: String?): Int? =
        location?.let { Regex("""/releases/tag/v1\.0\.(\d+)$""").find(it) }?.groupValues?.get(1)?.toIntOrNull()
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
