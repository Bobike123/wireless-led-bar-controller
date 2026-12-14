package ledbar.bt;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Typeface;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.function.IntConsumer;

/**
 * A choice between a few words; an amber block slides to the chosen one. Settings.java's tabs and choices.
 * A tab moves the block itself (choose); a box setting is rebuilt with `from` = its old value once the box confirms,
 * so the block only moves when the change really happened.
 */
class Segments extends FrameLayout {
    private final View block;
    private final LinearLayout labels;
    private final int pad;
    private int chosen, from;

    /** `chosen` < 0: none of the names. `from`: where the block starts before it slides to `chosen`. */
    Segments(Context c, String[] names, int chosen, int from, IntConsumer pick) {
        super(c);
        this.chosen = chosen;
        this.from = chosen < 0 || from < 0 ? chosen : from;
        float dp = c.getResources().getDisplayMetrics().density;
        pad = Math.round(4 * dp);
        setBackground(Look.sunken(Look.WELL, dp));
        setPadding(pad, pad, pad, pad);
        block = new View(c);
        block.setBackground(Look.raised(Look.AMBER, dp));
        block.setVisibility(chosen < 0 ? INVISIBLE : VISIBLE);
        addView(block, new LayoutParams(0, 0));
        labels = new LinearLayout(c);
        for (int i = 0; i < names.length; i++) {
            int n = i;
            TextView t = new TextView(c);
            t.setText(names[i]);
            t.setTextSize(14);
            t.setTypeface(null, Typeface.BOLD);
            t.setGravity(Gravity.CENTER);
            t.setTextColor(i == this.from ? 0xff000000 : Look.MUTED);
            t.setClickable(true);
            t.setOnClickListener(v -> {
                v.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
                pick.accept(n);
            });
            Look.press(t);
            labels.addView(t, new LinearLayout.LayoutParams(0, -1, 1));
        }
        addView(labels, new LayoutParams(-1, -1));
    }

    /** Slides the block to `i`. */
    void choose(int i) {
        int old = chosen;
        chosen = from = i;
        slide();
        paint(old, i);
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        super.onLayout(changed, l, t, r, b);
        int w = (r - l - 2 * pad) / labels.getChildCount();
        block.layout(pad, pad, pad + w, b - t - pad);
        if (from != chosen) {
            block.setTranslationX(from * w);
            slide();
            paint(from, chosen);
            from = chosen;
        } else if (changed) block.setTranslationX(Math.max(0, chosen) * w);
    }

    private void slide() {
        block.animate().translationX(chosen * block.getWidth()).setDuration(240).setInterpolator(Look.MOVE);
    }

    private void paint(int old, int now) {
        fade(old, 0xff000000, Look.MUTED);
        fade(now, Look.MUTED, 0xff000000);
    }

    private void fade(int i, int a, int b) {
        if (i < 0) return;
        ValueAnimator v = ValueAnimator.ofArgb(a, b).setDuration(240);
        v.addUpdateListener(x -> ((TextView) labels.getChildAt(i)).setTextColor((int) x.getAnimatedValue()));
        v.start();
    }
}
