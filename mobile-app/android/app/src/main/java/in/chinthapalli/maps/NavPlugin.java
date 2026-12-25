package in.chinthapalli.maps;

import android.Manifest;
import android.accounts.AccountManager;
import android.annotation.SuppressLint;
import android.app.NotificationManager;
import android.content.Context;
import android.content.Intent;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.location.LocationRequest;
import android.media.AudioAttributes;
import android.os.Build;
import android.os.Bundle;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.Settings;
import android.speech.tts.TextToSpeech;
import android.view.WindowManager;
import androidx.activity.result.ActivityResult;
import androidx.core.content.ContextCompat;
import androidx.core.location.LocationManagerCompat;
import com.getcapacitor.JSObject;
import com.getcapacitor.PermissionState;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.ActivityCallback;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;

/** GPS once a second, background guidance, spoken directions, screen kept on. */
@CapacitorPlugin(
    name = "Nav",
    permissions = {
        @Permission(alias = "location", strings = { Manifest.permission.ACCESS_COARSE_LOCATION, Manifest.permission.ACCESS_FINE_LOCATION }),
        @Permission(alias = "notifications", strings = { "android.permission.POST_NOTIFICATIONS" })
    }
)
public class NavPlugin extends Plugin implements LocationListener {

    private LocationManager lm;
    private TextToSpeech tts;
    private boolean ttsReady, watching, guiding;

    @Override
    public void load() {
        lm = (LocationManager) getContext().getSystemService(Context.LOCATION_SERVICE);
        tts = new TextToSpeech(getContext(), s -> {
            ttsReady = s == TextToSpeech.SUCCESS;
            if (ttsReady) tts.setAudioAttributes(new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_ASSISTANCE_NAVIGATION_GUIDANCE)
                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build());
        });
    }

    // ---- location ----
    @PluginMethod
    public void watch(PluginCall call) {
        if (precise() || getPermissionState("location") == PermissionState.GRANTED) begin(call);
        else requestPermissionForAlias("location", call, "locationAnswered");
    }

    @PermissionCallback
    private void locationAnswered(PluginCall call) {
        begin(call);
    }

    private boolean has(String p) {
        return ContextCompat.checkSelfPermission(getContext(), p) == android.content.pm.PackageManager.PERMISSION_GRANTED;
    }

    private boolean precise() {
        return has(Manifest.permission.ACCESS_FINE_LOCATION);
    }

    @SuppressLint("MissingPermission")
    private void begin(PluginCall call) {
        JSObject r = new JSObject();
        boolean coarse = has(Manifest.permission.ACCESS_COARSE_LOCATION);
        r.put("allowed", precise() || coarse);
        r.put("precise", precise());
        r.put("on", LocationManagerCompat.isLocationEnabled(lm));
        if (precise() || coarse) {
            lm.removeUpdates(this);
            watching = true;
            if (Build.VERSION.SDK_INT >= 31 && lm.hasProvider(LocationManager.FUSED_PROVIDER)) {
                LocationRequest q = new LocationRequest.Builder(1000).setMinUpdateIntervalMillis(500)
                    .setQuality(LocationRequest.QUALITY_HIGH_ACCURACY).build();
                lm.requestLocationUpdates(LocationManager.FUSED_PROVIDER, q, getContext().getMainExecutor(), this);
                if (precise() && lm.getAllProviders().contains(LocationManager.GPS_PROVIDER))
                    lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, q, getContext().getMainExecutor(), this);
            } else {
                for (String p : new String[] { LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER })
                    if (lm.getAllProviders().contains(p) && (precise() || p.equals(LocationManager.NETWORK_PROVIDER)))
                        lm.requestLocationUpdates(p, 1000, 0, this, Looper.getMainLooper());
            }
        }
        call.resolve(r);
    }

    private long satelliteAt = -10000;

    @Override
    public void onLocationChanged(Location l) {
        // The satellite position has the true speed and direction. The mixed or network position is
        // smoothed and late, so it is used only while the satellites are silent or weak.
        long now = SystemClock.elapsedRealtime();
        if (LocationManager.GPS_PROVIDER.equals(l.getProvider())) {
            if (!l.hasAccuracy() || l.getAccuracy() <= 35) satelliteAt = now;
        } else if (now - satelliteAt < 3500) return;
        JSObject o = new JSObject();
        o.put("lat", l.getLatitude());
        o.put("lon", l.getLongitude());
        o.put("acc", l.hasAccuracy() ? l.getAccuracy() : 50);
        if (l.hasSpeed()) o.put("speed", l.getSpeed());
        if (l.hasBearing()) o.put("heading", l.getBearing());
        o.put("time", l.getTime());
        notifyListeners("location", o);
    }

    @Override
    public void onProviderDisabled(String p) {
        sendOnOff();
    }

    @Override
    public void onProviderEnabled(String p) {
        sendOnOff();
    }

    @Override
    public void onStatusChanged(String p, int s, Bundle b) {}

    private void sendOnOff() {
        JSObject o = new JSObject();
        o.put("on", LocationManagerCompat.isLocationEnabled(lm));
        notifyListeners("gps", o);
    }

    @PluginMethod
    public void openSettings(PluginCall call) {
        boolean app = Boolean.TRUE.equals(call.getBoolean("app", false));
        Intent i = app
            ? new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, android.net.Uri.fromParts("package", getContext().getPackageName(), null))
            : new Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS);
        getActivity().startActivity(i);
        call.resolve();
    }

    // ---- guidance that survives a dark screen ----
    @PluginMethod
    public void startGuidance(PluginCall call) {
        if (Build.VERSION.SDK_INT >= 33 && getPermissionState("notifications") == PermissionState.PROMPT)
            requestPermissionForAlias("notifications", call, "notificationsAnswered");
        else guide(call);
    }

    @PermissionCallback
    private void notificationsAnswered(PluginCall call) {
        guide(call); // guidance works without the notification too
    }

    private void guide(PluginCall call) {
        try {
            ContextCompat.startForegroundService(getContext(), new Intent(getContext(), NavService.class)
                .putExtra("title", call.getString("title")).putExtra("text", call.getString("text")));
            guiding = true;
            call.resolve();
        } catch (RuntimeException e) {
            call.reject("Background guidance could not start: " + e.getMessage());
        }
    }

    @PluginMethod
    public void updateGuidance(PluginCall call) {
        if (guiding && (Build.VERSION.SDK_INT < 33 || has("android.permission.POST_NOTIFICATIONS")))
            getContext().getSystemService(NotificationManager.class)
                .notify(NavService.ID, NavService.notification(getContext(), call.getString("title", ""), call.getString("text", "")));
        call.resolve();
    }

    @PluginMethod
    public void stopGuidance(PluginCall call) {
        guiding = false;
        getContext().stopService(new Intent(getContext(), NavService.class));
        call.resolve();
    }

    // Without guidance there is no reason to use GPS behind a dark screen.
    @Override
    protected void handleOnStop() {
        if (watching && !guiding) lm.removeUpdates(this);
    }

    @Override
    protected void handleOnStart() {
        if (watching && !guiding) notifyListeners("resume", new JSObject());
    }

    @Override
    protected void handleOnDestroy() {
        lm.removeUpdates(this);
        getContext().stopService(new Intent(getContext(), NavService.class));
        if (tts != null) tts.shutdown();
    }

    // ---- who is using the app ----
    /** Android's own list of the Google accounts on this phone. Android gives only the address, never the password. */
    @PluginMethod
    public void pickAccount(PluginCall call) {
        try {
            startActivityForResult(call, AccountManager.newChooseAccountIntent(null, null, new String[] { "com.google" }, null, null, null, null), "accountPicked");
        } catch (android.content.ActivityNotFoundException e) {
            call.resolve(new JSObject());
        }
    }

    @ActivityCallback
    private void accountPicked(PluginCall call, ActivityResult result) {
        if (call == null) return;
        JSObject r = new JSObject();
        if (result.getData() != null) r.put("email", result.getData().getStringExtra(AccountManager.KEY_ACCOUNT_NAME));
        call.resolve(r);
    }

    /** Stays the same when the app is installed again on this phone; another phone or another app gets another number. */
    @SuppressLint("HardwareIds")
    @PluginMethod
    public void device(PluginCall call) throws NoSuchAlgorithmException {
        String id = Settings.Secure.getString(getContext().getContentResolver(), Settings.Secure.ANDROID_ID) + ":" + getContext().getPackageName();
        StringBuilder s = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-256").digest(id.getBytes(StandardCharsets.UTF_8))) s.append(String.format(Locale.ROOT, "%02x", b));
        JSObject r = new JSObject();
        r.put("id", s.toString());
        call.resolve(r);
    }

    // ---- screen and voice ----
    @PluginMethod
    public void keepAwake(PluginCall call) {
        boolean on = Boolean.TRUE.equals(call.getBoolean("on", false));
        getActivity().runOnUiThread(() -> {
            if (on) getActivity().getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            else getActivity().getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            call.resolve();
        });
    }

    /** Colours the strips behind the clock and the navigation bar like the app, so that nothing glares at night. */
    @PluginMethod
    public void bars(PluginCall call) {
        boolean dark = Boolean.TRUE.equals(call.getBoolean("dark", false));
        getActivity().runOnUiThread(() -> {
            android.view.Window w = getActivity().getWindow();
            int c = dark ? 0xFF17211D : 0xFFFFFFFF;
            w.getDecorView().setBackgroundColor(c);
            ((android.view.View) getBridge().getWebView().getParent()).setBackgroundColor(c);
            androidx.core.view.WindowInsetsControllerCompat k = androidx.core.view.WindowCompat.getInsetsController(w, w.getDecorView());
            k.setAppearanceLightStatusBars(!dark);
            k.setAppearanceLightNavigationBars(!dark);
            call.resolve();
        });
    }

    @PluginMethod
    public void hasVoice(PluginCall call) {
        JSObject r = new JSObject();
        r.put("ok", ttsReady && tts.isLanguageAvailable(Locale.forLanguageTag(call.getString("lang", "en-IN"))) >= TextToSpeech.LANG_AVAILABLE);
        call.resolve(r);
    }

    @PluginMethod
    public void speak(PluginCall call) {
        if (ttsReady) {
            tts.setLanguage(Locale.forLanguageTag(call.getString("lang", "en-IN")));
            tts.speak(call.getString("text", ""), Boolean.TRUE.equals(call.getBoolean("flush", true)) ? TextToSpeech.QUEUE_FLUSH : TextToSpeech.QUEUE_ADD, null, "nav");
        }
        call.resolve();
    }

    @PluginMethod
    public void hush(PluginCall call) {
        if (ttsReady) tts.stop();
        call.resolve();
    }
}
