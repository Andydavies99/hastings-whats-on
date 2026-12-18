package uk.hastings.whatson

import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.glance.appwidget.updateAll
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch

internal val Scheme = darkColorScheme(
    primary = Color(0xFFF2B84B), onPrimary = Color(0xFF12171E),
    background = Color(0xFF12171E), surface = Color(0xFF12171E),
    onBackground = Color(0xFFF1F4F8), onSurface = Color(0xFFF1F4F8), onSurfaceVariant = Color(0xFFA3AEBC),
)

/** Category filters. Also the widget's configure step. */
class SettingsActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val bars = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT) // light icons on our dark screen
        enableEdgeToEdge(bars, bars)
        val widgetId = intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, AppWidgetManager.INVALID_APPWIDGET_ID)
        if (widgetId != AppWidgetManager.INVALID_APPWIDGET_ID) {
            // The defaults are usable, so leaving by Back still adds the widget.
            setResult(RESULT_OK, Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, widgetId))
        }
        val manager = AppWidgetManager.getInstance(this)
        val provider = ComponentName(this, WhatsOnReceiver::class.java)
        val canAdd = manager.isRequestPinAppWidgetSupported && manager.getAppWidgetIds(provider).isEmpty()
        setContent {
            MaterialTheme(Scheme) {
                Surface(Modifier.fillMaxSize()) {
                    val filters by Settings.flow(this).collectAsState(null)
                    filters?.let { current ->
                        SettingsScreen(
                            current,
                            onCategories = { keys, on -> change { Settings.setVisible(this, keys, on) } },
                            onUnverified = { on -> change { Settings.setShowUnverified(this, on) } },
                            onAddWidget = if (canAdd) {
                                { manager.requestPinAppWidget(provider, null, null) }
                            } else null,
                            onDone = ::finish,
                        )
                    }
                }
            }
        }
    }

    private fun change(write: suspend () -> Unit) {
        lifecycleScope.launch {
            write()
            WhatsOnWidget().updateAll(applicationContext)
        }
    }
}

@Composable
private fun SettingsScreen(
    filters: Filters,
    onCategories: (List<String>, Boolean) -> Unit,
    onUnverified: (Boolean) -> Unit,
    onAddWidget: (() -> Unit)?,
    onDone: () -> Unit,
) {
    val all = Category.entries.map { it.key }
    Column(Modifier.safeDrawingPadding()) {
        LazyColumn(Modifier.weight(1f).padding(horizontal = 20.dp)) {
            item {
                Text("Show in the widget", Modifier.padding(top = 20.dp).semantics { heading() },
                    style = MaterialTheme.typography.headlineSmall)
                Row(Modifier.padding(bottom = 4.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TextButton({ onCategories(all, true) }) { Text("Show all") }
                    TextButton({ onCategories(all, false) }) { Text("Hide all") }
                }
            }
            item {
                Row(
                    Modifier.fillMaxWidth().heightIn(min = 56.dp)
                        .toggleable(filters.showUnverified, role = Role.Switch, onValueChange = onUnverified),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(Modifier.weight(1f).padding(end = 16.dp)) {
                        Text("Show unverified regulars", style = MaterialTheme.typography.bodyLarge)
                        Text("Weekly events nobody has confirmed lately. Check before you go.",
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            style = MaterialTheme.typography.bodySmall)
                    }
                    Switch(filters.showUnverified, null)
                }
            }
            Group.entries.forEach { group ->
                item {
                    Row(Modifier.padding(top = 20.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.size(10.dp).background(Color(group.color), CircleShape))
                        Text(group.label, Modifier.padding(start = 10.dp).semantics { heading() },
                            style = MaterialTheme.typography.titleSmall)
                    }
                }
                items(Category.entries.filter { it.group == group }) { category ->
                    val on = category.key !in filters.hidden
                    Row(
                        Modifier.fillMaxWidth().heightIn(min = 48.dp).toggleable(on, role = Role.Checkbox) {
                            onCategories(listOf(category.key), it)
                        },
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Checkbox(on, null, colors = CheckboxDefaults.colors(
                            checkedColor = Color(group.color), checkmarkColor = Color(0xFF12171E)))
                        Text(category.label, Modifier.padding(start = 14.dp))
                    }
                }
            }
        }
        Row(Modifier.fillMaxWidth().padding(20.dp, 12.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (onAddWidget != null) OutlinedButton(onAddWidget, Modifier.weight(1f)) { Text("Add widget") }
            Button(onDone, Modifier.weight(1f)) { Text("Done") }
        }
    }
}
