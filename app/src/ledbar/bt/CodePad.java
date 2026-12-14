package ledbar.bt;

import android.animation.ObjectAnimator;
import android.content.Context;
import android.graphics.drawable.StateListDrawable;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;
import android.view.animation.DecelerateInterpolator;
import android.view.animation.OvershootInterpolator;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.function.Consumer;

/**
 * The 4-digit code screen: four slots and our own number keys (no system keyboard). Used by Main.java to get in and
 * by its "Change code". It only collects digits; firmware/ledbar/gate.h decides whether they are right. All motion goes
 * through view animators, so it stops by itself when Android's animations are switched off.
 */
class CodePad extends ScrollView {
    private final Consumer<String> done;
    private final LinearLayout both, head, keys, row;
    private final TextView title, note;
    private final TextView[] slot = new TextView[4];
    private final StringBuilder typed = new StringBuilder();
    private final float dp;
    private boolean closed;   // no typing: an answer is awaited, or the box locked us out
    private int lockLeft;
    private final Runnable tick = new Runnable() {
        @Override public void run() {
            if (lockLeft <= 0) { clear(); note.setText("Try again."); return; }
            note.setText("Too many wrong codes. Wait " + lockLeft-- + " s.");
            postDelayed(this, 1000);
        }
    };
    private final Runnable hide = () -> { for (int i = 0; i < typed.length(); i++) slot[i].setText("●"); };

    CodePad(Context c, boolean big, Consumer<String> done) {
        super(c);
        this.done = done;
        dp = c.getResources().getDisplayMetrics().density;
        setFillViewport(true);
        setBackgroundColor(0xff000000);
        setClickable(true);

        title = text(big ? 28 : 24, Look.INK);
        title.setTypeface(null, android.graphics.Typeface.BOLD);
        note = text(big ? 18 : 16, Look.MUTED);
        note.setMinLines(2);
        row = new LinearLayout(c);
        row.setGravity(Gravity.CENTER);
        row.setClipChildren(false);
        for (int i = 0; i < 4; i++) {
            slot[i] = text(30, 0xff000000);
            slot[i].setTypeface(null, android.graphics.Typeface.BOLD);
            LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(px(58), px(70));
            p.setMargins(px(6), 0, px(6), 0);
            row.addView(slot[i], p);
        }
        head = column();
        head.addView(title);
        head.addView(row, gap(20));
        head.addView(note, gap(10));

        keys = column();
        int key = big ? 86 : 74;
        String[][] layout = {{"1", "2", "3"}, {"4", "5", "6"}, {"7", "8", "9"}, {"", "0", "⌫"}};
        for (String[] line : layout) {
            LinearLayout l = new LinearLayout(c);
            for (String label : line) {
                View v = label.isEmpty() ? new View(c) : key(label);
                LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(px(key), px(key));
                p.setMargins(px(9), px(6), px(9), px(6));
                l.addView(v, p);
            }
            keys.addView(l);
        }
        both = new LinearLayout(c);
        both.setGravity(Gravity.CENTER);
        both.setPadding(px(16), px(12), px(16), px(12));
        both.addView(head, new LinearLayout.LayoutParams(px(big ? 380 : 320), -2));
        both.addView(keys, new LinearLayout.LayoutParams(-2, -2));
        addView(both);
    }

    /** Wide screens get the slots left and the keys right. */
    void arrange(boolean wide) { both.setOrientation(wide ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL); }

    /** Empty slots under a new title; the keys rise in one after another. */
    void reset(String heading, String text) {
        title.setText(heading);
        note.setText(text);
        clear();
        int n = 0;
        for (int r = 0; r < keys.getChildCount(); r++) {
            LinearLayout l = (LinearLayout) keys.getChildAt(r);
            for (int i = 0; i < l.getChildCount(); i++) {
                View v = l.getChildAt(i);
                v.setAlpha(0);
                v.setTranslationY(px(28));
                v.animate().alpha(1).translationY(0).setStartDelay(n++ * 28L).setDuration(240)
                        .setInterpolator(new DecelerateInterpolator(2));
            }
        }
    }

    void heading(String s) { title.setText(s); }

    /** Shake the slots and start again. */
    void wrong(String text) {
        note.setText(text);
        performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
        for (TextView s : slot) {
            paint(s, 0xff2a1012);
            s.setTextColor(Look.RED);
        }
        ObjectAnimator.ofFloat(row, "translationX", 0, -px(18), px(16), -px(12), px(9), -px(5), 0).setDuration(420).start();
        postDelayed(this::clear, 450);
    }

    /** The bar lights up, left half white and right half amber, then `after` runs. */
    void success(Runnable after) {
        closed = true;
        note.setText("");
        removeCallbacks(hide);
        for (int i = 0; i < 4; i++) {
            TextView s = slot[i];
            int color = i < 2 ? Look.INK : Look.AMBER;
            s.postDelayed(() -> {
                s.setText("");
                s.setBackground(Look.raised(color, 2 * dp));
                pop(s, 1.18f);
            }, i * 90L);
        }
        postDelayed(after, 650);
    }

    /** The box refuses codes for a while (firmware/ledbar/gate.h LOCK_MS). */
    void lock(int seconds) {
        clear();
        closed = true;
        lockLeft = seconds;
        removeCallbacks(tick);
        tick.run();
    }

    private void clear() {
        removeCallbacks(tick);
        removeCallbacks(hide);
        typed.setLength(0);
        closed = false;
        for (TextView s : slot) {
            s.setText("");
            s.setTextColor(0xff000000);
            paint(s, Look.WELL);
        }
    }

    private void press(String label) {
        if (closed) return;
        performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
        removeCallbacks(hide);
        hide.run();
        if (label.equals("⌫")) {
            if (typed.length() == 0) return;
            typed.setLength(typed.length() - 1);
            TextView s = slot[typed.length()];
            s.setText("");
            paint(s, Look.WELL);
            pop(s, .82f);
            return;
        }
        if (typed.length() == 4) return;
        note.setText("");
        TextView s = slot[typed.length()];
        typed.append(label);
        s.setText(label);
        s.setBackground(Look.raised(Look.AMBER, 2 * dp));
        pop(s, .85f);
        postDelayed(hide, 600);   // the digit shows briefly, then becomes a dot
        if (typed.length() == 4) {
            closed = true;
            String code = typed.toString();
            postDelayed(() -> done.accept(code), 220);
        }
    }

    private void pop(View v, float from) {
        v.setScaleX(from);
        v.setScaleY(from);
        v.animate().scaleX(1).scaleY(1).setStartDelay(0).setDuration(280).setInterpolator(new OvershootInterpolator(3));
    }

    private Button key(String label) {
        Button b = new Button(getContext());
        b.setText(label);
        b.setContentDescription(label.equals("⌫") ? "Delete" : label);
        b.setTextSize(28);
        b.setAllCaps(false);
        b.setStateListAnimator(null);
        b.setPadding(0, 0, 0, 0);
        StateListDrawable face = Look.key(Look.FACE, Look.AMBER, 2 * dp);
        face.setExitFadeDuration(220);
        b.setBackground(face);
        b.setTextColor(new android.content.res.ColorStateList(
                new int[][]{{android.R.attr.state_pressed}, {}}, new int[]{0xff000000, Look.INK}));
        b.setOnTouchListener((v, e) -> {
            int a = e.getActionMasked();
            if (a == MotionEvent.ACTION_DOWN) v.animate().scaleX(.9f).scaleY(.9f).setStartDelay(0).setDuration(80);
            else if (a == MotionEvent.ACTION_UP || a == MotionEvent.ACTION_CANCEL)
                v.animate().scaleX(1).scaleY(1).setStartDelay(0).setDuration(200);
            return false;
        });
        b.setOnClickListener(v -> press(label));
        return b;
    }

    /** A slot: a flat outlined box. */
    private void paint(View v, int fill) { v.setBackground(Look.sunken(fill, 2 * dp)); }

    private TextView text(int sp, int color) {
        TextView t = new TextView(getContext());
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setGravity(Gravity.CENTER);
        return t;
    }

    private LinearLayout column() {
        LinearLayout l = new LinearLayout(getContext());
        l.setOrientation(LinearLayout.VERTICAL);
        l.setGravity(Gravity.CENTER_HORIZONTAL);
        l.setClipChildren(false);
        return l;
    }

    private LinearLayout.LayoutParams gap(int top) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
        p.topMargin = px(top);
        return p;
    }

    private int px(int v) { return Math.round(v * dp); }
}
