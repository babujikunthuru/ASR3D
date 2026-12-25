package in.chinthapalli.maps;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.IBinder;
import androidx.core.app.NotificationCompat;
import androidx.core.app.ServiceCompat;

/** Keeps guidance and GPS running while the screen is off or another app is open. */
public class NavService extends Service {

    static final String CHANNEL = "guidance";
    static final int ID = 7;

    static Notification notification(android.content.Context c, String title, String text) {
        c.getSystemService(NotificationManager.class).createNotificationChannel(
            new NotificationChannel(CHANNEL, "Navigation", NotificationManager.IMPORTANCE_LOW)
        );
        Intent open = new Intent(c, MainActivity.class).setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return new NotificationCompat.Builder(c, CHANNEL)
            .setSmallIcon(R.drawable.ic_nav)
            .setContentTitle(title)
            .setContentText(text)
            .setContentIntent(PendingIntent.getActivity(c, 0, open, PendingIntent.FLAG_IMMUTABLE))
            .setCategory(NotificationCompat.CATEGORY_NAVIGATION)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .build();
    }

    @Override
    public int onStartCommand(Intent i, int flags, int startId) {
        String title = i == null ? null : i.getStringExtra("title");
        String text = i == null ? null : i.getStringExtra("text");
        ServiceCompat.startForeground(
            this, ID, notification(this, title == null ? "Navigating" : title, text == null ? "" : text),
            ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION
        );
        return START_NOT_STICKY;
    }

    @Override
    public void onTaskRemoved(Intent i) {
        stopSelf(); // the app was swiped away: stop using GPS
    }

    @Override
    public IBinder onBind(Intent i) {
        return null;
    }
}
