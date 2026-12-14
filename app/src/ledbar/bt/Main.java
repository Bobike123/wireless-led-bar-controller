package ledbar.bt;

import android.util.Log;
import android.app.AlertDialog;
import android.net.ConnectivityManager;
import android.net.Network;
import android.text.InputFilter;
import android.text.InputType;
import android.Manifest;
import android.app.Activity;
import android.bluetooth.*;
import android.bluetooth.le.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.Color;
import android.os.*;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.util.*;
import java.util.function.Consumer;

/**
 * The app's one screen. Disconnected: the badge and the
 * hold-to-connect button (Hold.java). Then the 4-digit code (CodePad.java) if none is saved, then the box's switch
 * page (taken from firmware/ledbar/page.h by build.sh) under Disconnect, Settings (Settings.java) and Info. bt.js swaps the
 * page's fetch for the GATT reads and writes here, so the switch logic stays in the page. Talks to
 * firmware/ledbar/ledbar.ino. After the first accepted code the app connects by itself when opened; once connecting it keeps
 * looking and reconnecting until Cancel or Disconnect, or until the box refuses this phone. Leaving sends nothing.
 *
 * Second link: the box's own Wi-Fi (Wifi.java), showing the page the box serves (firmware/ledbar/page.h), switching only.
 * Which one to start with is the box's setting, learned over Bluetooth and remembered here ("net"); the start
 * screen can switch by hand. Settings always go over Bluetooth.
 */
public class Main extends Activity {
    static final UUID SVC = UUID.fromString("6e400001-b5a3-f393-e0a9-e50e24dcca9e");
    static final UUID CHR = UUID.fromString("6e400002-b5a3-f393-e0a9-e50e24dcca9e");
    static final UUID LIST = UUID.fromString("6e400003-b5a3-f393-e0a9-e50e24dcca9e");
    static final String STATE = "[0-9a-f]{8} [012] [0-9]{1,10} [01]( [01])?";   // ledbar.ino status(): ..., owner, default link (not on v1)
    static final String BOX = "http://192.168.4.1/", PAGE = "file:///android_asset/box.html", INFO = "file:///android_asset/info/index.html";
    // the box page's two switches coming in, run once it has loaded
    static final String RISE = "if(!matchMedia('(prefers-reduced-motion:reduce)').matches)"
            + "document.querySelectorAll('main>section').forEach((e,i)=>e.animate("
            + "[{opacity:0,transform:'translateY(32px) scale(.95)'},{opacity:1,transform:'none'}],"
            + "{duration:300,delay:i*70,easing:'cubic-bezier(.23,1,.32,1)',fill:'backwards'}))";

    final Handler ui = new Handler(Looper.getMainLooper());   // all fields below are touched on this thread only
    /** One GATT operation: write (null = none) then read `from`; `got` gets the text, or null if it failed. */
    static final class Op {
        final BluetoothGattCharacteristic from;
        final String write;
        final long until;          // a switch command that waited longer than this is dropped
        final Consumer<String> got;
        Op(BluetoothGattCharacteristic from, String write, long until, Consumer<String> got) {
            this.from = from; this.write = write; this.until = until; this.got = got;
        }
    }
    final ArrayDeque<Op> todo = new ArrayDeque<>();
    Op doing;                                                 // Android allows one GATT operation at a time
    BluetoothGatt gatt;
    BluetoothGattCharacteristic chr, list;
    BluetoothLeScanner scanner;
    BluetoothDevice pairing;    // non-null while Android asks for the PIN
    boolean wanted;             // Connect was held, and not cancelled since
    boolean started, ready, shown, askedOn;
    boolean in, owner;          // the box took the code; this phone may change its settings
    boolean asking;             // a code is on its way to the box and it has not answered
    int silent;                 // times in a row the link failed while asking: a pairing the box has forgotten
    String changing, first;     // "Change code": non-null while typing it, first = the digits to repeat
    CodePad pad;
    Settings settings;
    Button gear;
    SharedPreferences saved;    // "code": set after the box accepted it. "net", "pass": the box's default link and Wi-Fi
    Wifi wifi;
    boolean byWifi;             // the link to use next: the box's default, unless switched on the start screen
    Network wifiNet;            // non-null while connected over Wi-Fi
    boolean wantSettings;       // Settings was pressed on Wi-Fi: open them once Bluetooth is up
    String fix;                 // app/boxfix.js, patched into the box's page (old WebViews)
    TextView other, password;
    AlertDialog dialog;
    WebView web, info;
    TextView hint;
    LinearLayout retryRow;    // "Try again" and Disconnect, above the switches after the link dropped
    Button back, connect, disconnect, about;   // the top bar (topBar() decides which of them show)
    Hold hold;
    ScrollView front;           // the disconnected screen
    LinearLayout frontRow;      // badge and button: above each other, or side by side when the screen is wide

    final Runnable again = this::go;
    final Runnable revealed = this::reveal;

    final Set<String> heard = new HashSet<>();   // addresses seen by this search, only counted
    final ScanCallback found = new ScanCallback() {
        @Override public void onScanResult(int type, ScanResult r) {
            // The search is unfiltered (see go()), so pick out the box here: it advertises SVC (firmware/ledbar/ledbar.ino).
            if (heard.add(r.getDevice().getAddress()) && heard.size() % 5 == 1) Log.i("ledbar", "heard " + heard.size() + " devices");
            List<ParcelUuid> u = r.getScanRecord() == null ? null : r.getScanRecord().getServiceUuids();
            if (u == null || !u.contains(new ParcelUuid(SVC))) return;
            Log.i("ledbar", "box heard, rssi " + r.getRssi());
            ui.post(() -> {
                if (scanner == null || gatt != null) return;
                stopScan();
                say("Found it. Connecting…");
                gatt = r.getDevice().connectGatt(Main.this, false, link, BluetoothDevice.TRANSPORT_LE);
            });
        }
        @Override public void onScanFailed(int code) { ui.post(() -> { scanner = null; retry("Search failed (" + code + ")."); }); }
    };

    final BluetoothGattCallback link = new BluetoothGattCallback() {
        @Override public void onConnectionStateChange(BluetoothGatt g, int code, int state) {
            ui.post(() -> {
                if (g != gatt) return;
                if (state == BluetoothProfile.STATE_CONNECTED) {
                    if (!g.requestMtu(247)) g.discoverServices();   // room for a phone name and the list
                } else if (pairing != null) close();   // the bond receiver decides: retrying now would pair twice
                else lost();
            });
        }
        @Override public void onMtuChanged(BluetoothGatt g, int mtu, int code) {
            ui.post(() -> { if (g == gatt) g.discoverServices(); });
        }
        @Override public void onServicesDiscovered(BluetoothGatt g, int code) {
            ui.post(() -> {
                if (g != gatt) return;
                BluetoothGattService s = g.getService(SVC);
                chr = s == null ? null : s.getCharacteristic(CHR);
                list = s == null ? null : s.getCharacteristic(LIST);
                if (chr == null || list == null) { lost(); return; }
                if (g.getDevice().getBondState() == BluetoothDevice.BOND_BONDED) { connected(); return; }
                pairing = g.getDevice();
                say("Pairing. Say yes if Android asks.");
                pairing.createBond();
            });
        }
        @Override public void onCharacteristicRead(BluetoothGatt g, BluetoothGattCharacteristic c, int code) {
            String s = code == BluetoothGatt.GATT_SUCCESS ? c.getStringValue(0) : null;
            ui.post(() -> { if (g == gatt) done(s); });
        }
        @Override public void onCharacteristicWrite(BluetoothGatt g, BluetoothGattCharacteristic c, int code) {
            ui.post(() -> {   // every command is followed by a read: the box's answer
                if (g != gatt || doing == null) return;
                if (code != BluetoothGatt.GATT_SUCCESS || !g.readCharacteristic(doing.from)) done(null);
            });
        }
    };

    final BroadcastReceiver bond = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent i) {
            BluetoothDevice d = i.getParcelableExtra(BluetoothDevice.EXTRA_DEVICE);
            if (pairing == null || d == null || !d.equals(pairing)) return;
            int now = i.getIntExtra(BluetoothDevice.EXTRA_BOND_STATE, 0);
            if (now == BluetoothDevice.BOND_BONDED) {
                pairing = null;
                if (chr != null && list != null) connected();
                else go();   // the link dropped while pairing: find it again, no PIN this time
            } else if (now == BluetoothDevice.BOND_NONE) {   // stop here, or Android would ask for the PIN for ever
                stop("Pairing failed. Forget ledbar-bt in Android's Bluetooth settings, then hold again.");
            }
        }
    };

    /** bt.js calls this: a read (empty command) or a command followed by a read. The answer goes to bt(id, state). */
    class Bridge {
        @JavascriptInterface public void ask(int id, String command) {
            ui.post(() -> {
                if (!in) { answer(id, null); return; }
                send(chr, command.isEmpty() ? null : command, SystemClock.elapsedRealtime() + 1500, got -> {
                    if (got != null && got.matches(STATE)) answer(id, link(got));
                    else {
                        answer(id, null);
                        if (got != null && in) refused(got);
                    }
                });
            });
        }
    }

    /** An accepted status: notes the box's default link, returns the "<boot> <state> <n>" the page understands. */
    String link(String status) {
        String[] f = status.split(" ");
        remember(f.length > 4 && f[4].equals("1"));
        return f[0] + " " + f[1] + " " + f[2];
    }

    /** The box's default link (status or Settings' list). Only a change overrides a choice made by hand. */
    void remember(boolean wifiDefault) {
        if (saved.getBoolean("net", false) == wifiDefault) return;
        saved.edit().putBoolean("net", wifiDefault).apply();
        byWifi = wifiDefault;
        label();
    }

    /** The start screen's "Use ... instead": drop what there is and connect the other way. */
    void use(boolean overWifi) {
        stop("");
        byWifi = overWifi;
        label();
        wanted = true;
        askedOn = false;
        busy();
        if (byWifi) go(); else ask();
    }

    void label() {
        other.setText(byWifi ? "Use Bluetooth instead" : "Use Wi-Fi instead");
        password.setVisibility(byWifi ? View.VISIBLE : View.GONE);
    }

    void wifiUp(Network n) {
        getSystemService(ConnectivityManager.class).bindProcessToNetwork(n);   // or the page is looked for over mobile data
        wifiNet = n;
        if (shown) { topBar(); return; }   // as openPage()
        web.setVisibility(View.INVISIBLE);
        load.run();
    }

    void wifiDown(String why) {
        if (why.isEmpty()) lost();
        else stop(why);
    }

    /** Asks for the box's page until it is there; onPageFinished retries a failed load sooner. */
    final Runnable load = new Runnable() {
        @Override public void run() {
            ui.removeCallbacks(this);
            if (wifiNet == null || shown) return;
            web.loadUrl(BOX);
            ui.postDelayed(this, 8000);
        }
    };

    /** A number-pad dialog for the Wi-Fi password (digits only, 8 or more, gate.h isPass). */
    void askPass(String ok, Consumer<String> got) {
        if (dialog != null && dialog.isShowing()) return;
        EditText in = new EditText(this);
        in.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_VARIATION_PASSWORD);
        in.setFilters(new InputFilter[]{new InputFilter.LengthFilter(63)});
        in.setHint("Numbers only, at least 8");
        dialog = new AlertDialog.Builder(this).setTitle("Wi-Fi password").setView(in)
                .setPositiveButton(ok, null).setNegativeButton("Cancel", (d, w) -> { if (byWifi && !shown) stop(""); })
                .setOnCancelListener(d -> { if (byWifi && !shown) stop(""); }).create();
        dialog.getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE);
        dialog.show();
        dialog.getButton(DialogInterface.BUTTON_POSITIVE).setOnClickListener(v -> {
            String pass = in.getText().toString();
            if (!pass.matches("[0-9]{8,63}")) { in.setError("At least 8 numbers"); return; }   // stays open
            dialog.dismiss();
            got.accept(pass);
        });
        in.requestFocus();
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.BLACK);
        // Android 11+: keep clear of the status and navigation bars if the system draws the app under them
        if (Build.VERSION.SDK_INT >= 30) root.setOnApplyWindowInsetsListener((v, in) -> {
            android.graphics.Insets s = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            v.setPadding(s.left, s.top, s.right, s.bottom);
            return WindowInsets.CONSUMED;
        });

        LinearLayout top = new LinearLayout(this);
        top.setGravity(Gravity.CENTER_VERTICAL);
        top.setPadding(dp(12), dp(6), dp(12), dp(6));
        top.setMinimumHeight(dp(56));
        back = pill("‹ Back");
        connect = pill("Cancel");
        disconnect = pill("Disconnect");
        disconnect.setTextColor(Look.RED);
        about = pill("Info");
        gear = pill("Settings");
        saved = getSharedPreferences("ledbar", MODE_PRIVATE);
        byWifi = saved.getBoolean("net", false);
        wifi = new Wifi(this);
        try (java.util.Scanner all = new java.util.Scanner(getAssets().open("boxfix.js"), "UTF-8")) {
            fix = all.useDelimiter("\\A").next();
        } catch (java.io.IOException e) { throw new IllegalStateException(e); }
        top.addView(back);
        top.addView(connect);
        top.addView(new View(this), new LinearLayout.LayoutParams(0, 1, 1));
        for (Button b : new Button[]{disconnect, gear, about}) {
            LinearLayout.LayoutParams apart = new LinearLayout.LayoutParams(-2, -2);
            apart.leftMargin = dp(8);
            top.addView(b, apart);
        }
        root.addView(top);
        View stripe = new View(this) {   // slanted livery under the header: the bar's two colours
            @Override protected void onDraw(android.graphics.Canvas c) {
                android.graphics.Paint p = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
                float w = getWidth(), h = getHeight();
                float[][] bands = {{0, .58f}, {.60f, .78f}, {.80f, .88f}};
                for (int n = 0; n < 3; n++) {
                    android.graphics.Path q = new android.graphics.Path();
                    q.moveTo(w * bands[n][0] + (n == 0 ? 0 : h), 0);
                    q.lineTo(w * bands[n][1] + h, 0);
                    q.lineTo(w * bands[n][1], h);
                    q.lineTo(n == 0 ? 0 : w * bands[n][0], h);
                    p.setColor(n == 0 ? Look.DARK : n == 1 ? Look.AMBER : Look.INK);
                    c.drawPath(q, p);
                }
            }
        };
        root.addView(stripe, new LinearLayout.LayoutParams(-1, dp(6)));

        retryRow = new LinearLayout(this);
        retryRow.setPadding(dp(12), dp(10), dp(12), 0);
        retryRow.setVisibility(View.GONE);
        Button retryNow = pill("Try again"), drop = pill("Disconnect");
        drop.setTextColor(Look.RED);
        retryNow.setOnClickListener(v -> {
            retryNow.setText("Connecting…");
            ui.postDelayed(() -> retryNow.setText("Try again"), 3000);
            close();   // a fresh attempt, not the one that may be hanging
            go();
        });
        drop.setOnClickListener(v -> stop("Disconnected."));
        retryRow.addView(retryNow, new LinearLayout.LayoutParams(0, -2, 1));
        LinearLayout.LayoutParams gap = new LinearLayout.LayoutParams(0, -2, 1);
        gap.leftMargin = dp(10);
        retryRow.addView(drop, gap);
        root.addView(retryRow);

        boolean tablet = getResources().getConfiguration().smallestScreenWidthDp >= 600;
        ImageView badge = new ImageView(this);
        badge.setImageResource(R.drawable.badge);
        badge.setContentDescription("LED bar");
        badge.setColorFilter(0xffd8dbe2, android.graphics.PorterDuff.Mode.MULTIPLY);   // softer white
        badge.setAdjustViewBounds(true);
        LinearLayout side = new LinearLayout(this);
        side.setOrientation(LinearLayout.VERTICAL);
        side.setGravity(Gravity.CENTER_HORIZONTAL);
        hold = new Hold(this, tablet ? 222 : 170, () -> { wanted = true; askedOn = false; busy(); if (byWifi) go(); else ask(); });
        side.addView(hold, new LinearLayout.LayoutParams(-2, -2));
        hint = new TextView(this);
        hint.setTextColor(Look.MUTED);
        hint.setTextSize(tablet ? 19 : 16);
        hint.setGravity(Gravity.CENTER);
        hint.setPadding(dp(24), dp(16), dp(24), dp(4));
        side.addView(hint, new LinearLayout.LayoutParams(dp(tablet ? 420 : 320), -2));
        other = choice(side, () -> use(!byWifi));
        password = choice(side, () -> askPass("Connect", p -> { saved.edit().putString("pass", p).apply(); use(true); }));
        password.setText("Change Wi-Fi password");
        label();

        frontRow = new LinearLayout(this);
        frontRow.setGravity(Gravity.CENTER);
        frontRow.setPadding(dp(16), dp(8), dp(16), dp(16));
        frontRow.addView(badge, new LinearLayout.LayoutParams(dp(tablet ? 400 : 300), -2));
        frontRow.addView(side, new LinearLayout.LayoutParams(-2, -2));
        front = new ScrollView(this);
        front.setFillViewport(true);
        front.addView(frontRow);

        web = view();
        web.getSettings().setSupportZoom(false);   // a zoomed switch page has no way back
        web.addJavascriptInterface(new Bridge(), "Ble");   // only the bundled page is ever loaded here
        info = view();
        settings = new Settings(this, command -> send(chr, command, 0, got -> ui.postDelayed(this::refreshSettings, 250)));   // lets the choice's block start moving
        pad = new CodePad(this, tablet, this::typed);
        FrameLayout body = new FrameLayout(this);
        body.addView(front);
        body.addView(web);
        body.addView(settings);
        body.addView(pad);
        body.addView(info);
        for (View v : new View[]{web, settings, pad, info}) v.setVisibility(View.GONE);
        root.addView(body, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(root);
        arrange(getResources().getConfiguration());

        back.setOnClickListener(v -> goBack());
        connect.setOnClickListener(v -> stop("Cancelled."));
        disconnect.setOnClickListener(v -> stop("Disconnected."));
        about.setOnClickListener(v -> showInfo(true));
        gear.setOnClickListener(v -> showSettings(!Look.open(settings)));   // "Done" goes back to Power and Mode
        registerReceiver(bond, new IntentFilter(BluetoothDevice.ACTION_BOND_STATE_CHANGED));

        off("Press and hold the button to join the bar.");
        Look.rise(badge, 0);
        Look.rise(side, 90);
        if (byWifi ? saved.contains("pass") : saved.contains("code") && allowed()) { wanted = true; busy(); }   // in once = connect by itself from now on
    }

    /** Wide screens (tablet, or a phone on its side) get the badge left and the button right. */
    void arrange(Configuration c) {
        boolean wide = c.screenWidthDp > c.screenHeightDp && c.screenWidthDp >= 600;
        frontRow.setOrientation(wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        pad.arrange(wide);
        settings.fit();
    }

    @Override
    public void onConfigurationChanged(Configuration c) {   // rotation: the activity is not recreated (manifest)
        super.onConfigurationChanged(c);
        arrange(c);
    }

    @Override protected void onStart() { super.onStart(); started = true; go(); }

    @Override protected void onStop() { started = false; stopScan(); super.onStop(); }

    @Override protected void onDestroy() {
        ui.removeCallbacksAndMessages(null);
        unregisterReceiver(bond);
        close();
        super.onDestroy();
    }

    TextView choice(LinearLayout column, Runnable run) {
        TextView t = new TextView(this);
        t.setTextColor(Look.AMBER);
        t.setTextSize(15);
        t.setPaintFlags(t.getPaintFlags() | android.graphics.Paint.UNDERLINE_TEXT_FLAG);
        Look.press(t);
        t.setGravity(Gravity.CENTER);
        t.setMinHeight(dp(48));
        t.setPadding(dp(16), 0, dp(16), 0);
        t.setOnClickListener(v -> run.run());
        column.addView(t, new LinearLayout.LayoutParams(-2, -2));
        return t;
    }

    String[] needed() {
        return Build.VERSION.SDK_INT >= 31
                ? new String[]{Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT}
                : new String[]{Manifest.permission.ACCESS_FINE_LOCATION};   // Android 11 and older: scanning needs it
    }

    boolean allowed() {
        for (String p : needed()) if (checkSelfPermission(p) != PackageManager.PERMISSION_GRANTED) return false;
        return true;
    }

    /** After a hold: ask for the permissions if they are missing, else start looking. */
    void ask() {
        if (allowed()) go();
        else requestPermissions(needed(), 1);
    }

    @Override public void onRequestPermissionsResult(int code, String[] p, int[] r) {
        if (allowed()) go();
        else if (r.length > 0) stop("Bluetooth permission is needed. Allow it in Android's settings, then hold again.");
    }

    /** The status line under the hold button; it fades in when the words change. */
    void say(String s) {
        if (s.contentEquals(hint.getText())) return;
        hint.setText(s);
        hint.setAlpha(0);
        hint.animate().alpha(1).setStartDelay(0).setDuration(220);
    }

    /** Looks for the box unless already looking or connected. */
    void go() {
        ui.removeCallbacks(again);
        if (!wanted || !started) return;
        if (byWifi) {
            String pass = saved.getString("pass", null);
            if (pass == null) askPass("Connect", p -> { saved.edit().putString("pass", p).apply(); go(); });
            else if (!wifi.busy()) {
                say("Looking for the bar's Wi-Fi. The first time, Android asks you to allow it.");
                wifi.join(pass);
            }
            return;
        }
        if (pairing != null || gatt != null || scanner != null || !allowed()) return;
        BluetoothAdapter a = getSystemService(BluetoothManager.class).getAdapter();
        if (a == null) { stop("This device has no Bluetooth LE."); return; }
        if (!a.isEnabled() || a.getBluetoothLeScanner() == null) {
            if (!askedOn) { askedOn = true; startActivity(new Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE)); }
            retry("Turn Bluetooth on.");
            return;
        }
        say(Build.VERSION.SDK_INT >= 31 ? "Looking for the bar. Is the box powered?"
                : "Looking for the bar. Is the box powered? Location must be on.");
        scanner = a.getBluetoothLeScanner();
        heard.clear();
        Log.i("ledbar", "search started");
        scanner.startScan(null,   // no hardware filter: with one, the owner's phone never reported the box
                new ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build(), found);
    }

    void retry(String why) {
        say(why);
        ui.removeCallbacks(again);
        ui.postDelayed(again, 2000);
    }

    void stopScan() {
        if (scanner == null) return;
        try { scanner.stopScan(found); } catch (IllegalStateException bluetoothOff) { }
        scanner = null;
    }

    /** Linked and paired: give the box the saved code, or ask for it. */
    void connected() {
        if (ready) return;
        ready = true;
        String code = saved.getString("code", null);
        if (code == null) askCode("Enter the code", "");
        else { say("Connected. Checking the code…"); enter(code); }
    }

    void askCode(String heading, String text) {
        if (changing == null) {   // getting in: the pad replaces whatever is there
            shown = false;        // so reveal() brings the page back afterwards
            Look.gone(web);
            Look.gone(settings);
            pad.reset(heading, text);
            Look.rise(pad, 0);
        } else {                  // "Change code": it slides over the settings
            pad.reset(heading, text);
            Look.enter(pad);
        }
        topBar();
    }

    /** The "p" command (ledbar.ino onWrite): the code, and the name this phone has in the owner's list. */
    void enter(String code) {
        String name = getSystemService(BluetoothManager.class).getAdapter().getName();
        name = (name == null ? Build.MODEL : name).replaceAll("[^ -{}~]", "").trim();
        if (name.length() > 20) name = name.substring(0, 20);
        asking = true;
        send(chr, "p " + code + " " + name, 0, got -> {
            if (got != null) { asking = false; silent = 0; }
            if (got != null && got.matches(STATE)) {
                saved.edit().putString("code", code).apply();
                in = true;
                link(got);
                owner = got.split(" ")[3].equals("1");
                if (Look.open(pad)) pad.success(this::openPage);
                else openPage();
            } else if (got == null) lost();
            else refused(got);
        });
    }

    /** The box did not let us in, or no longer does. */
    void refused(String why) {
        if (changing != null) { changing = null; Look.gone(pad); }
        boolean typing = Look.open(pad);
        in = false;
        if (why.equals("code")) {
            boolean stale = !typing && saved.contains("code");
            saved.edit().remove("code").apply();
            if (!typing) askCode("Enter the code", stale ? "The saved code no longer works." : "");
            else pad.wrong("Wrong code.");
        } else if (why.matches("wait [0-9]{1,3}")) {
            if (!typing) askCode("Enter the code", "");
            pad.lock(Integer.parseInt(why.substring(5)));
        } else if (why.equals("blocked")) stop("The owner disconnected this phone.");
        else if (why.equals("closed")) stop("This phone is new to the box. The owner must switch on \"Let new phones join\".");
        else if (why.equals("full")) stop("The box already knows 8 phones. The owner must remove one.");
        else lost();
    }

    /** CodePad has 4 digits: to get in, or as the new code of "Change code" (typed twice). */
    void typed(String code) {
        if (changing == null) { enter(code); return; }
        if (first == null) { first = code; pad.reset("Repeat the new code", ""); return; }
        if (!first.equals(code)) { first = null; pad.heading("New code"); pad.wrong("They differ. Type the new code again."); return; }
        send(chr, "c " + code, 0, got -> {
            if (got == null || !got.matches(STATE)) { first = null; pad.heading("New code"); pad.wrong("Not saved. Try again."); return; }
            saved.edit().putString("code", code).apply();
            pad.success(() -> { if (changing != null) showSettings(true); });
        });
    }

    void changeCode() {
        changing = "new";
        first = null;
        askCode("New code", "4 digits. Other phones will have to type it.");
    }

    /** Settings' "Forget this box": the next connection asks for the code again. */
    void forget() {
        saved.edit().remove("code").apply();
        stop("Forgotten. Hold the button to join again.");
    }

    /** Code accepted: load the switch page behind the loading animation. reveal() runs when it is there. */
    void openPage() {
        if (!in) return;
        Look.fade(pad, () -> { });
        if (shown) { topBar(); return; }   // back after a drop: the page is still there and finds the box by itself
        Look.gone(web);   // it may still be fading out from a disconnect a moment ago
        web.setVisibility(View.INVISIBLE);
        web.loadUrl(PAGE);
        topBar();
    }

    /** Settings slide in over the switch page (firmware/ledbar/page.h), or back out to it. */
    void showSettings(boolean show) {
        Log.i("ledbar", "settings " + show);
        ui.removeCallbacks(poll);
        changing = null;
        Look.back(pad);
        if (show) {
            Look.gone(info);
            if (!Look.open(settings)) settings.open(wifiNet != null);
            Look.enter(settings);
            refreshSettings();
        } else {
            web.setVisibility(View.VISIBLE);
            Look.back(settings);
        }
        topBar();
    }

    /** Settings' only button while on Wi-Fi: change the link, and open the settings once it is up. */
    void toBluetooth() {
        use(false);
        wantSettings = true;
    }

    /** The one place that says which top-bar buttons are there: Back in every menu, Disconnect in Settings. */
    void topBar() {
        boolean i = Look.open(info), st = Look.open(settings), menu = i || st || changing != null;
        boolean dropped = shown && !in && wifiNet == null;   // on the switch page without a box (lost())
        button(retryRow, dropped && !menu);
        button(back, menu);
        button(connect, !menu && wanted && !shown);
        button(disconnect, st && !i && changing == null);
        gear.setText(st ? "Done" : "Settings");
        button(gear, shown && !dropped && !i && changing == null);
        button(about, !menu);
    }

    void button(View b, boolean want) {
        if (!want) Look.gone(b);
        else if (b.getVisibility() != View.VISIBLE) Look.rise(b, 0);
    }

    final Runnable poll = this::refreshSettings;

    /** Read the phone list now and every 2 s while the settings are on screen. */
    void refreshSettings() {
        ui.removeCallbacks(poll);
        if (!in || !Look.open(settings)) return;
        send(list, null, 0, got -> {
            if (got == null || !Look.open(settings)) return;
            settings.show(owner, got);
            ui.removeCallbacks(poll);
            ui.postDelayed(poll, 2000);
        });
    }

    void reveal() {
        if (!(in || wifiNet != null) || shown) return;
        ui.removeCallbacks(revealed);
        long left = hold.left();   // the box is often faster than the button's 1 s bar: let it reach the end first
        if (left > 0) { ui.postDelayed(revealed, left); return; }
        Log.i("ledbar", "connected, bar full");
        shown = true;
        hold.set(Hold.DONE);
        say("");
        topBar();
        // a tablet is the car's dashboard: it stays lit
        if (getResources().getConfiguration().smallestScreenWidthDp >= 600)
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        BluetoothGatt mine = gatt;
        ui.postDelayed(() -> {
            if (gatt != mine || !shown) return;
            if (wantSettings) { wantSettings = false; ui.postDelayed(() -> { if (in && shown) showSettings(true); }, 300); }
            Look.gone(web);
            web.setAlpha(0);
            web.setVisibility(View.VISIBLE);
            web.animate().alpha(1).setStartDelay(0).setDuration(250).withEndAction(() -> front.setVisibility(View.GONE));
            web.evaluateJavascript(RISE, null);
        }, 450);
    }

    /** The box went away while it was wanted: back to the start screen, and look for it again. */
    void lost() {
        Log.i("ledbar", "link lost");
        String why = "Lost the bar. Looking for it again.";
        if (asking && ++silent >= 2)   // e.g. the box was wiped but Android still holds the old pairing
            why = "No answer from the box. If this stays, Cancel and forget ledbar-bt in Android's Bluetooth settings.";
        close();
        if (wanted && shown) {   // the switch page stays (it greys itself: "No connection"), topBar() adds the row
            ui.removeCallbacks(poll);
            Look.back(settings);
            Look.fade(pad, () -> { });
            web.setVisibility(View.VISIBLE);
            topBar();
        } else {
            off("");
            if (!wanted) return;
            busy();
        }
        retry(why);
    }

    /** Disconnect, Cancel or a reason to give up. Sends nothing: the relays stay as they are until ignition off. */
    void stop(String why) {
        wanted = asking = wantSettings = false;
        silent = 0;
        pairing = null;
        close();
        off(why);
    }

    void close() {
        ready = in = false;
        changing = null;
        ui.removeCallbacks(poll);
        ui.removeCallbacks(again);
        ui.removeCallbacks(load);
        stopScan();
        wifi.leave();
        wifiNet = null;
        if (gatt != null) { gatt.close(); gatt = null; }
        chr = list = null;
        doing = null;
        todo.clear();   // the page is unloaded right after (off), so nobody waits for these
    }

    void busy() {
        hold.set(Hold.BUSY);
        topBar();
    }

    /** Back to the start screen: what was open fades away while the hold button comes up. */
    void off(String why) {
        Log.i("ledbar", "off " + why);
        shown = false;
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        Look.fade(pad, () -> { });
        Look.fade(settings, () -> { });
        Look.fade(web, () -> web.loadUrl("about:blank"));   // not before: the page would blank while still visible
        if (front.getVisibility() != View.VISIBLE) Look.rise(front, 60);
        hold.set(wanted ? Hold.BUSY : Hold.IDLE);
        say(why);
        topBar();
    }

    void send(BluetoothGattCharacteristic from, String write, long until, Consumer<String> got) {
        if (!ready) { got.accept(null); return; }
        todo.add(new Op(from, write, until, got));
        next();
    }

    void next() {
        if (doing != null || !ready) return;
        doing = todo.poll();
        if (doing == null) return;
        // no late switching (the page gives up after 2 s)
        if (doing.until > 0 && SystemClock.elapsedRealtime() > doing.until) { done(null); return; }
        boolean sent;
        if (doing.write == null) sent = gatt.readCharacteristic(doing.from);
        else { chr.setValue(doing.write); sent = gatt.writeCharacteristic(chr); }
        if (!sent) done(null);
    }

    void done(String got) {
        if (doing == null) return;
        Op op = doing;
        doing = null;
        op.got.accept(got);
        next();
    }

    void answer(int id, String state) {
        web.evaluateJavascript("window.bt&&bt(" + id + "," + (state == null ? "null" : "'" + state + "'") + ")", null);
    }

    void showInfo(boolean show) {
        if (show && info.getUrl() == null) info.loadUrl(INFO);
        if (show) Look.enter(info);
        else Look.back(info);
        topBar();
    }

    /** The top bar's Back, and Android's: one step out of whatever menu is open. */
    void goBack() {
        if (Look.open(info)) {
            if (info.canGoBack()) info.goBack();
            else showInfo(false);
        } else if (changing != null) showSettings(true);
        else if (Look.open(settings)) showSettings(false);
    }

    /** Outside the menus: while connected it only hides the app. */
    @Override
    public void onBackPressed() {
        if (Look.open(info) || changing != null || Look.open(settings)) goBack();
        else if (wanted) moveTaskToBack(true);
        else super.onBackPressed();
    }

    WebView view() {
        WebView w = new WebView(this);
        w.setBackgroundColor(Color.BLACK);
        w.getSettings().setJavaScriptEnabled(true);
        w.getSettings().setDomStorageEnabled(true);          // the wiring page keeps its tick boxes
        w.getSettings().setBuiltInZoomControls(true);      // pinch the drawings; the switch page forbids its own gestures
        w.getSettings().setDisplayZoomControls(false);
        w.getSettings().setUseWideViewPort(true);
        w.getSettings().setLoadWithOverviewMode(true);
        w.setWebViewClient(new WebViewClient() {
            // low memory (the head unit has 1 GB) kills the page's process: start over, or Android kills the app
            @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) { recreate(); return true; }
            // only the box and the bundled pages: nothing else is ever opened
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                String u = r.getUrl().toString();
                return !(u.startsWith(BOX) || u.startsWith("file:///android_asset/"));
            }
            @Override public void onPageFinished(WebView v, String url) {
                if (v != web) return;
                if (PAGE.equals(url)) { reveal(); return; }
                if (wifiNet == null || !url.startsWith(BOX)) return;
                // an error page also "finishes": only the box's own page has the Power switch
                v.evaluateJavascript("if(document.getElementById('p')){" + fix + "\n}!!document.getElementById('p')", ok -> {
                    if ("true".equals(ok)) reveal();
                    else if (wifiNet != null && !shown) { ui.removeCallbacks(load); ui.postDelayed(load, 1000); }
                });
            }
        });
        return w;
    }

    /** A comic-ink button (Look.java). */
    Button pill(String label) {
        Button b = new Button(this);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextSize(13);
        b.setTypeface(null, android.graphics.Typeface.BOLD);
        b.setMinHeight(dp(44));
        b.setMinimumHeight(dp(44));
        b.setMinWidth(0);
        b.setMinimumWidth(0);
        b.setStateListAnimator(null);
        float d = getResources().getDisplayMetrics().density;
        b.setBackground(Look.key(Look.FACE, 0xff1b1e27, d));
        b.setPadding(dp(16), 0, dp(19), dp(3));   // after the background; the extra is its shadow
        b.setTextColor(Look.INK);
        Look.press(b);
        return b;
    }

    int dp(int v) { return Math.round(v * getResources().getDisplayMetrics().density); }
}
