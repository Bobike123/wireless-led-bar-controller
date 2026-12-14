package ledbar.bt;

import android.content.Intent;
import android.net.*;
import android.net.wifi.WifiConfiguration;
import android.net.wifi.WifiManager;
import android.net.wifi.WifiNetworkSpecifier;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings.Panel;

/**
 * Joins the box's own Wi-Fi "ledbar" (firmware/ledbar/ledbar.ino startWifi), for Main.java. 
 * The box is recognised by the address it hands out,
 * 192.168.4.x: reading the Wi-Fi's name would need the location permission. Everything runs on the UI thread.
 */
class Wifi {
    private final Main app;
    private final ConnectivityManager net;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private ConnectivityManager.NetworkCallback joined;   // non-null while we hold or ask for the Wi-Fi
    private int added = -1;                               // Android 8/9: the network we saved, removed on leaving

    Wifi(Main app) {
        this.app = app;
        net = app.getSystemService(ConnectivityManager.class);
    }

    boolean busy() { return joined != null; }

    /** Calls app.wifiUp(network) when on the bar's Wi-Fi, app.wifiDown(why) once ("" = it was lost). */
    void join(String pass) {
        if (joined != null) return;
        on();
        for (Network n : net.getAllNetworks()) if (onBar(n)) { watch(); return; }   // already on its Wi-Fi
        if (Build.VERSION.SDK_INT < 29) { watch(); joinOld(pass, joined, 0); return; }
        NetworkRequest want = new NetworkRequest.Builder()
                .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
                .removeCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)   // the box has no internet
                .setNetworkSpecifier(new WifiNetworkSpecifier.Builder().setSsid("ledbar").setWpa2Passphrase(pass).build())
                .build();
        joined = new ConnectivityManager.NetworkCallback() {
            @Override public void onAvailable(Network n) { ui.post(() -> { if (joined == this) app.wifiUp(n); }); }
            @Override public void onLost(Network n) { down(this, ""); }
            @Override public void onUnavailable() {
                down(this, "Not connected. Check the Wi-Fi password, and that the box's Wi-Fi is on.");
            }
        };
        request(want, joined, 20);
    }

    private void down(ConnectivityManager.NetworkCallback from, String why) {
        ui.post(() -> { if (joined == from) app.wifiDown(why); });
    }

    /** Android 10+: asks once Wi-Fi is on (waits up to 10 s). */
    private void request(NetworkRequest want, ConnectivityManager.NetworkCallback mine, int tries) {
        if (joined != mine) return;   // cancelled meanwhile
        if (!wifi().isWifiEnabled() && tries > 0) { ui.postDelayed(() -> request(want, mine, tries - 1), 500); return; }
        net.requestNetwork(want, mine);
    }

    /** Reports a Wi-Fi with the bar's addresses as soon as there is one (at once if it already is). */
    private void watch() {
        joined = new ConnectivityManager.NetworkCallback() {
            Network bar;   // UI thread only
            @Override public void onLinkPropertiesChanged(Network n, LinkProperties l) {
                ui.post(() -> { if (joined == this && bar == null && onBar(n)) { bar = n; app.wifiUp(n); } });
            }
            @Override public void onLost(Network n) { ui.post(() -> { if (joined == this && n.equals(bar)) app.wifiDown(""); }); }
        };
        net.registerNetworkCallback(new NetworkRequest.Builder().addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
                .removeCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET).build(), joined);
    }

    /** Android 8 and 9 (the car's head unit): no specifier, so save the network and switch the device to it. */
    @SuppressWarnings("deprecation")
    private void joinOld(String pass, ConnectivityManager.NetworkCallback mine, int wait) {
        if (joined != mine) return;
        for (Network n : net.getAllNetworks()) if (onBar(n)) return;   // watch() has it
        if (wait <= 0 && wifi().isWifiEnabled()) {
            wait = 10;
            WifiConfiguration c = new WifiConfiguration();
            c.SSID = "\"ledbar\"";
            c.preSharedKey = '"' + pass + '"';
            int id = wifi().addNetwork(c);
            if (id != -1) added = id;
            else if (wifi().getConfiguredNetworks() != null)   // saved by hand: not ours to change, but we may switch to it
                for (WifiConfiguration k : wifi().getConfiguredNetworks()) if ("\"ledbar\"".equals(k.SSID)) id = k.networkId;
            if (id != -1) { wifi().enableNetwork(id, true); wifi().reconnect(); }
        }
        int next = wait - 1;
        ui.postDelayed(() -> joinOld(pass, mine, next), 1000);
    }

    /** Android 8/9 switches Wi-Fi on by itself; newer ones show their Wi-Fi panel for one tap. */
    @SuppressWarnings("deprecation")
    private void on() {
        if (wifi().isWifiEnabled() || wifi().setWifiEnabled(true)) return;
        if (Build.VERSION.SDK_INT >= 29) app.startActivity(new Intent(Panel.ACTION_WIFI));
    }

    private WifiManager wifi() { return app.getApplicationContext().getSystemService(WifiManager.class); }

    private boolean onBar(Network n) {
        NetworkCapabilities can = net.getNetworkCapabilities(n);
        LinkProperties link = net.getLinkProperties(n);
        if (can == null || link == null || !can.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) return false;
        for (LinkAddress a : link.getLinkAddresses())
            if (a.getAddress().getHostAddress().startsWith("192.168.4.")) return true;
        return false;
    }

    /** Sends nothing to the box: the relays stay as they are. */
    @SuppressWarnings("deprecation")
    void leave() {
        if (joined != null) {
            try { net.unregisterNetworkCallback(joined); }
            catch (IllegalArgumentException notYetAsked) { }
            joined = null;
        }
        net.bindProcessToNetwork(null);
        if (added != -1) { wifi().removeNetwork(added); wifi().reconnect(); added = -1; }
    }
}
