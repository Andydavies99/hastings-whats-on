package uk.hastings.whatson

import android.app.Application
import android.content.Context
import android.util.Log
import androidx.glance.appwidget.updateAll
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.util.concurrent.TimeUnit

class App : Application() {
    override fun onCreate() {
        super.onCreate()
        FetchWorker.schedule(this)
    }
}

class FetchWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result = try {
        Updates.check(applicationContext)
        FeedStore.download(applicationContext)
        WhatsOnWidget().updateAll(applicationContext)
        Result.success()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        Log.w("WhatsOn", "Fetch failed; keeping the saved events", e)
        if (runAttemptCount < 4) Result.retry() else Result.failure()
    }

    companion object {
        private val online = Constraints(requiredNetworkType = NetworkType.CONNECTED)

        /** The first run happens straight away, then every 24 hours. */
        fun schedule(context: Context) {
            WorkManager.getInstance(context).enqueueUniquePeriodicWork(
                "daily-fetch", ExistingPeriodicWorkPolicy.KEEP,
                PeriodicWorkRequestBuilder<FetchWorker>(24, TimeUnit.HOURS).setConstraints(online).build(),
            )
        }

        fun now(context: Context) {
            WorkManager.getInstance(context).enqueueUniqueWork(
                "fetch-now", ExistingWorkPolicy.REPLACE,
                OneTimeWorkRequestBuilder<FetchWorker>().setConstraints(online).build(),
            )
        }
    }
}
