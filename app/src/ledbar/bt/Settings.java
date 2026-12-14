package ledbar.bt;

import android.graphics.Typeface;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.View;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.HashMap;
import java.util.Map;
import java.util.function.Consumer;
import java.util.function.IntConsumer;

/**
 * The settings screen: tabs for Bluetooth, Wi-Fi and the light bar, whose pages slide sideways. Main.java reads the
 * box's list characteristic and hands the text to show(); every change is written as a command (`send`) that
 * firmware/ledbar/ledbar.ino's onWrite understands. Only the owner phone gets a list. Back, Done and Disconnect are in
 * Main's top bar.
 */
class Settings extends LinearLayout {
    static final String[] STATES = {"Off", "Normal", "Off-road"};
    private static final int WIFI = 1;

    private final Main app;
    private final Consumer<String> send;
    private final Segments tabs;
    private final FrameLayout pages;
    private final ScrollView[] page = new ScrollView[3];          // Bluetooth, Wi-Fi, Light bar
    private final LinearLayout[] column = new LinearLayout[3];
    private final Map<String, Integer> was = new HashMap<>();     // each choice's last value, so a change slides
    private int tab;
    private String shownList;
    private LinearLayout into;   // the column being filled

    Settings(Main app, Consumer<String> send) {
        super(app);
        this.app = app;
        this.send = send;
        setOrientation(VERTICAL);
        setGravity(Gravity.CENTER_HORIZONTAL);
        setBackgroundColor(0xff000000);
        setClickable(true);
        tabs = new Segments(app, new String[]{"Bluetooth", "Wi-Fi", "Light bar"}, tab, tab, this::turn);
        LayoutParams top = new LayoutParams(-1, app.dp(56));
        top.setMargins(app.dp(20), app.dp(10), app.dp(20), app.dp(4));
        addView(tabs, top);
        pages = new FrameLayout(app);
        for (int i = 0; i < 3; i++) {
            column[i] = new LinearLayout(app);
            column[i].setOrientation(VERTICAL);
            column[i].setPadding(app.dp(20), 0, app.dp(20), app.dp(32));
            LinearLayout centre = new LinearLayout(app);
            centre.setGravity(Gravity.CENTER_HORIZONTAL);
            centre.addView(column[i], new LayoutParams(-1, -2));
            page[i] = new ScrollView(app);
            page[i].addView(centre);
            page[i].setVisibility(i == tab ? VISIBLE : GONE);
            pages.addView(page[i]);
        }
        addView(pages, new LayoutParams(-1, 0, 1));
    }

    /** At most 560 dp wide; again after a rotation (Main.arrange). */
    void fit() {
        int w = Math.min(app.getResources().getDisplayMetrics().widthPixels, app.dp(560));
        for (LinearLayout c : column) c.getLayoutParams().width = w;
        tabs.getLayoutParams().width = w - app.dp(40);
        requestLayout();
    }

    /** Before it slides in. Over Wi-Fi nothing can be changed: only the way to Bluetooth is offered. */
    void open(boolean overWifi) {
        shownList = null;
        was.clear();
        tabs.setVisibility(overWifi ? GONE : VISIBLE);
        for (int i = 0; i < 3; i++) {
            column[i].removeAllViews();
            page[i].animate().cancel();
            page[i].setTranslationX(0);
            page[i].setVisibility(i == (overWifi ? WIFI : tab) ? VISIBLE : GONE);
        }
        if (!overWifi) return;
        into = column[WIFI];
        heading("Connected over Wi-Fi");
        note("Settings are changed over Bluetooth.");
        wide(button("Use Bluetooth for settings", false, app::toBluetooth));
    }

    /** The old page slides off one side while the new one comes in from the other. */
    private void turn(int i) {
        if (i == tab) return;
        int w = pages.getWidth(), side = i > tab ? 1 : -1;
        ScrollView from = page[tab], to = page[i];
        tab = i;
        tabs.choose(i);
        from.animate().translationX(-side * w).setDuration(260).setInterpolator(Look.MOVE)
                .withEndAction(() -> from.setVisibility(GONE));
        to.animate().cancel();
        to.setTranslationX(side * w);
        to.setVisibility(VISIBLE);
        to.animate().translationX(0).setDuration(260).setInterpolator(Look.MOVE);
    }

    /** `list` = "<power-on state> <new phones> <default link> <amber ms> <wifi password>\n<i>|<name>|<blocked>|<online>|<paused>\n...", "" = not the owner. */
    void show(boolean owner, String list) {
        if (list.equals(shownList)) return;   // rebuilding under a finger would swallow the tap
        boolean first = shownList == null;
        shownList = list;
        for (LinearLayout c : column) c.removeAllViews();
        String[] lines = list.split("\n");
        if (owner && lines[0].matches("[012] [01]( [01] [0-9]{3,4} [0-9]{8,63})?")) {
            String[] head = lines[0].split(" ");
            boolean v2 = head.length == 5;   // v1 firmware has no link, password or amber time
            boolean net = v2 && head[2].equals("1");
            if (v2) {
                app.saved.edit().putString("pass", head[4]).apply();   // so the owner never types it
                app.remember(net);
            }
            bluetooth(lines, v2, net);
            wifi(v2, net);
            lightBar(head, v2);
        } else {
            for (LinearLayout c : column) {
                into = c;
                note("Only the first phone that joined the box (the owner) can change its settings.");
            }
            thisPhone(column[0]);
        }
        if (first) {   // the rows come up one after another, once per visit
            LinearLayout c = column[tab];
            for (int i = 0; i < c.getChildCount(); i++) Look.rise(c.getChildAt(i), 40 + Math.min(i, 8) * 30L);
        }
    }

    private void bluetooth(String[] lines, boolean v2, boolean net) {
        into = column[0];
        if (v2) {
            heading("Default connection");
            wide(button(net ? "Make Bluetooth the default" : "Bluetooth is the default", !net, () -> send.accept("n 0")));
        }
        heading("Code");
        wide(button("Change code", false, app::changeCode));
        heading("New phones");
        boolean open = lines[0].charAt(2) == '1';
        choice("join", new String[]{"Keep out", "Let in"}, open ? 1 : 0, i -> send.accept("o " + i));
        note(open ? "Anyone with the code can join now. Switch this off afterwards." : "Only the phones below can use the box.");
        for (int i = 1; i < lines.length; i++) phone(lines[i].split("\\|", -1));
        thisPhone(into);
    }

    private void wifi(boolean v2, boolean net) {
        into = column[WIFI];
        if (!v2) {
            heading("Wi-Fi");
            note("This box's firmware has no Wi-Fi yet.");
            return;
        }
        heading("Default connection");
        wide(button(net ? "Wi-Fi is the default" : "Make Wi-Fi the default", net, () -> send.accept("n 1")));
        note(net ? "The box runs its Wi-Fi \"ledbar\", used from the next connection. Anyone with its password can switch."
                : "The box's Wi-Fi is off. Making it the default switches it on.");
        heading("Password");
        wide(button("Change Wi-Fi password", false, () -> app.askPass("Save", p -> send.accept("w " + p))));
    }

    private void lightBar(String[] head, boolean v2) {
        into = column[2];
        int state = head[0].charAt(0) - '0';
        heading("When the box gets power");
        choice("power", STATES, state, i -> send.accept("d " + i));
        note(state == 2 ? "The light bar turns on by itself every time the ignition does."
                : state == 1 ? "Normal is on as soon as the box has power." : "Everything stays off until you slide.");
        if (!v2) return;
        int[] times = {500, 1000, 1500, 2000, 3000};
        String[] names = {"0.5 s", "1 s", "1.5 s", "2 s", "3 s"};
        int now = -1;
        for (int i = 0; i < times.length; i++) if (head[3].equals("" + times[i])) now = i;
        heading("Amber reset");
        choice("amber", names, now, i -> send.accept("a " + times[i]));
        note("How long the position light stays off going from Off-road to Normal. If the bar stays amber, pick a longer one.");
    }

    private void thisPhone(LinearLayout column) {
        into = column;
        heading("This phone");
        wide(button("Forget this box", false, app::forget));
    }

    private void phone(String[] f) {
        if (f.length != 5 || !f[0].matches("[0-7]")) return;
        String i = f[0];
        boolean me = i.equals("0"), blocked = f[2].equals("1"), online = f[3].equals("1"), paused = f[4].equals("1");
        LinearLayout panel = new LinearLayout(app);
        panel.setOrientation(VERTICAL);
        panel.setBackground(Look.sunken(Look.WELL, app.getResources().getDisplayMetrics().density));
        panel.setPadding(app.dp(14), app.dp(10), app.dp(14), app.dp(10));
        panel.addView(text(f[1].isEmpty() ? "Phone " + i : f[1], 17, Look.INK));
        panel.addView(text(me ? "This phone, owner" : blocked ? "Blocked" : paused ? "Disconnected until the box restarts"
                : online ? "Connected now" : "Not connected", 14, online && !blocked ? Look.AMBER : Look.MUTED));
        if (!me) {
            LinearLayout buttons = new LinearLayout(app);
            buttons.setGravity(Gravity.END);
            if (online) small(buttons, "Disconnect", () -> send.accept("k " + i));
            small(buttons, blocked || paused ? "Allow" : "Block", () -> send.accept("b " + i + (blocked || paused ? " 0" : " 1")));
            small(buttons, "Remove", () -> send.accept("f " + i));
            panel.addView(buttons);
        }
        LayoutParams p = new LayoutParams(-1, -2);
        p.topMargin = app.dp(10);
        into.addView(panel, p);
    }

    private void small(LinearLayout row, String label, Runnable run) {
        LayoutParams p = new LayoutParams(-2, app.dp(48));
        p.setMargins(app.dp(8), app.dp(8), 0, 0);
        row.addView(button(label, false, run), p);
    }

    private void choice(String name, String[] labels, int chosen, IntConsumer pick) {
        Integer old = was.put(name, chosen);
        wide(new Segments(app, labels, chosen, old == null ? chosen : old, pick));
    }

    private void wide(View v) { into.addView(v, new LayoutParams(-1, app.dp(56))); }

    private Button button(String label, boolean chosen, Runnable run) {
        Button b = app.pill(label);
        if (chosen) {
            b.setBackground(Look.sunken(Look.AMBER, app.getResources().getDisplayMetrics().density));
            b.setPadding(app.dp(16), 0, app.dp(16), 0);
            b.setTextColor(0xff000000);
        }
        b.setTextSize(14);
        b.setSelected(chosen);
        b.setOnClickListener(v -> {
            v.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
            run.run();
        });
        return b;
    }

    /** A section title as a comic caption box. */
    private void heading(String s) {
        TextView t = text(s, 15, 0xff000000);
        t.setTypeface(null, Typeface.BOLD);
        float dp = app.getResources().getDisplayMetrics().density;
        t.setBackground(Look.raised(Look.AMBER, dp));
        t.setPadding(app.dp(12), app.dp(6), app.dp(15), app.dp(11));   // the extra bottom/right is the shadow
        LayoutParams own = new LayoutParams(-2, -2);
        own.topMargin = app.dp(22);
        own.bottomMargin = app.dp(10);
        into.addView(t, own);
    }

    private void note(String s) {
        TextView t = text(s, 15, Look.MUTED);
        t.setPadding(0, app.dp(8), 0, app.dp(4));
        into.addView(t);
    }

    private TextView text(String s, int sp, int color) {
        TextView t = new TextView(app);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        return t;
    }
}
