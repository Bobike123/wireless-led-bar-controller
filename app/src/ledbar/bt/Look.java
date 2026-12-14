package ledbar.bt;

import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.LayerDrawable;
import android.graphics.drawable.StateListDrawable;
import android.view.MotionEvent;
import android.view.View;
import android.view.animation.Interpolator;
import android.view.animation.PathInterpolator;

/**
 * The app's look and motion: comic-ink controls (6 dp corners, bold outline, one hard shade band, a highlight and a
 * hard offset shadow) in the app's own colours (black, off-white, amber), and the moves every screen makes. Used by
 * Main, Settings, Segments, CodePad and Hold; firmware/ledbar/page.h draws the same in CSS. All motion is view animators, which
 * finish at once when Android's animations are switched off.
 */
final class Look {
    static final int INK = 0xffcbced6, MUTED = 0xff9aa1ad, AMBER = 0xffffb000, FACE = 0xff1d212b, WELL = 0xff14161c,
            DARK = 0xff272b35, RED = 0xffff5a4f;
    static final Interpolator OUT = new PathInterpolator(.23f, 1, .32f, 1);      // coming and going
    static final Interpolator MOVE = new PathInterpolator(.77f, 0, .175f, 1);    // moving across the screen
    private static final Object LEAVING = new Object();                          // tag of a view on its way out

    /** Stands on a hard shadow. */
    static Drawable raised(int fill, float dp) { return cel(fill, false, dp); }

    /** Pushed into its own shadow: what a raised one looks like under the finger. */
    static Drawable pushed(int fill, float dp) { return cel(fill, true, dp); }

    /** Flat, outlined, no shadow: wells, panels and whatever is already chosen. */
    static Drawable sunken(int fill, float dp) {
        LayerDrawable d = new LayerDrawable(new Drawable[]{box(bright(fill) ? 0xff000000 : 0xff3a3f4b, dp), box(fill, dp * .6f)});
        int w = Math.round(2.5f * dp);
        d.setLayerInset(1, w, w, w, w);
        return d;
    }

    private static Drawable cel(int fill, boolean down, float dp) {
        int lift = Math.round(3 * dp), w = Math.round(2.5f * dp), band = Math.round(4 * dp), shine = Math.max(1, Math.round(2 * dp));
        LayerDrawable d = new LayerDrawable(new Drawable[]{
                box(down ? 0 : fill == INK ? 0xff5c6070 : 0xff5c4300, dp),   // hard shadow
                box(bright(fill) ? 0xff000000 : INK, dp),                    // outline
                box(mix(fill, 0xff000000, bright(fill) ? .28f : .4f), dp * .6f),   // shade band
                box(mix(fill, 0xffffffff, bright(fill) ? .45f : .14f), dp * .6f),  // highlight
                box(fill, dp * .4f)});
        int off = down ? lift : 0, end = down ? 0 : lift;
        d.setLayerInset(0, lift, lift, 0, 0);
        d.setLayerInset(1, off, off, end, end);
        d.setLayerInset(2, off + w, off + w, end + w, end + w);
        d.setLayerInset(3, off + w, off + w, end + w, end + w + band);
        d.setLayerInset(4, off + w, off + w + shine, end + w, end + w + band);
        return d;
    }

    private static Drawable box(int color, float dp) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(6 * dp);
        return g;
    }

    private static boolean bright(int fill) { return fill == AMBER || fill == INK; }

    static int mix(int a, int b, float t) {
        int out = 0xff000000;
        for (int s = 0; s <= 16; s += 8) out |= Math.round(((a >> s) & 255) + (((b >> s) & 255) - ((a >> s) & 255)) * t) << s;
        return out;
    }

    /** A key: raised, pushed into its shadow (and turned `down`) while pressed. */
    static StateListDrawable key(int fill, int down, float dp) {
        StateListDrawable d = new StateListDrawable();
        d.addState(new int[]{android.R.attr.state_pressed}, pushed(down, dp));
        d.addState(new int[]{}, raised(fill, dp));
        return d;
    }

    /** Shrinks a little under the finger. */
    static void press(View view) {
        view.setOnTouchListener((v, e) -> {
            int a = e.getActionMasked();
            if (a == MotionEvent.ACTION_DOWN) v.animate().scaleX(.96f).scaleY(.96f).setStartDelay(0).setDuration(90);
            else if (a == MotionEvent.ACTION_UP || a == MotionEvent.ACTION_CANCEL)
                v.animate().scaleX(1).scaleY(1).setStartDelay(0).setDuration(160);
            return false;
        });
    }

    /** On screen and staying (a view that is on its way out is still VISIBLE, but no longer open). */
    static boolean open(View v) { return v.getVisibility() == View.VISIBLE && v.getTag() != LEAVING; }

    /** A menu slides in from the right... */
    static void enter(View v) {
        if (open(v)) return;
        boolean from = v.getVisibility() != View.VISIBLE;
        v.animate().cancel();
        if (from) v.setTranslationX(width(v));
        v.setTag(null);
        v.setAlpha(1);
        v.setScaleX(1);
        v.setScaleY(1);
        v.setTranslationY(0);
        v.setVisibility(View.VISIBLE);
        v.animate().translationX(0).setStartDelay(0).setDuration(260).setInterpolator(OUT);
    }

    /** ...and leaves the way it came. */
    static void back(View v) {
        if (!open(v)) return;
        v.setTag(LEAVING);
        v.animate().translationX(width(v)).setStartDelay(0).setDuration(210).setInterpolator(OUT).withEndAction(() -> gone(v));
    }

    /** Fades out where it stands (disconnect, or a screen that was answered), then runs `then`. */
    static void fade(View v, Runnable then) {
        if (v.getVisibility() != View.VISIBLE) { gone(v); then.run(); return; }
        v.animate().cancel();   // or an earlier `then` could still run
        v.setTag(LEAVING);
        v.animate().alpha(0).scaleX(.95f).scaleY(.95f).setStartDelay(0).setDuration(200).setInterpolator(OUT)
                .withEndAction(() -> { gone(v); then.run(); });
    }

    /** Gone at once, and back to its resting place; drops whatever it was doing. */
    static void gone(View v) {
        v.animate().cancel();
        v.setVisibility(View.GONE);
        v.setTag(null);
        v.setAlpha(1);
        v.setScaleX(1);
        v.setScaleY(1);
        v.setTranslationX(0);
        v.setTranslationY(0);
    }

    /** Comes up from just below while fading in. */
    static void rise(View v, long delay) {
        v.animate().cancel();
        v.setTag(null);
        v.setVisibility(View.VISIBLE);
        v.setAlpha(0);
        v.setScaleX(1);
        v.setScaleY(1);
        v.setTranslationY(22 * v.getResources().getDisplayMetrics().density);
        v.animate().alpha(1).translationY(0).setStartDelay(delay).setDuration(240).setInterpolator(OUT);
    }

    private static float width(View v) {
        int w = ((View) v.getParent()).getWidth();
        return w > 0 ? w : v.getResources().getDisplayMetrics().widthPixels;
    }
}
