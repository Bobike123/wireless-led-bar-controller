package ledbar.bt;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PathMeasure;
import android.graphics.drawable.Drawable;
import android.os.SystemClock;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;

/**
 * The start screen's button: the bar fills in HOLD_MS; held to a quarter it connects and fills the rest by itself. It also draws the loading and
 * "connected" animations, with a row of LEDs under it like the bar (white left half, amber right half). Main.java moves
 * it between IDLE, BUSY and DONE with set(). Drawn in the comic-ink style of Look.java.
 */
class Hold extends View {
    static final int IDLE = 0, BUSY = 1, DONE = 2;
    static final int HOLD_MS = 1000, LEDS = 12, TRACK = 0xff272b35, DARK = 0xff1c2028;

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path(), ring = new Path(), part = new Path();
    private final PathMeasure around;
    private final Drawable up, pushed;
    private final Runnable onHeld;
    private final float u;          // one unit = 1/200 of the disc, in px
    private int state = IDLE;
    private float held;             // 0..1, how full the ring is
    private boolean down;
    private long last, since;       // time of the previous frame; time the state was set
    private long pressed;           // when the finger went down, for the log
    private long full;              // when the bar of a BUSY button reaches the end

    Hold(Context c, int discDp, Runnable onHeld) {
        super(c);
        this.onHeld = onHeld;
        u = discDp * c.getResources().getDisplayMetrics().density / 200;
        float r = 100 * u, x = 140 * u, y = 104 * u, edge = c.getResources().getDisplayMetrics().density;
        ring.moveTo(x, y - r);   // from the top middle, clockwise
        float k = 12 * u;   // corner
        ring.lineTo(x + r - k, y - r);
        ring.quadTo(x + r, y - r, x + r, y - r + k);
        ring.lineTo(x + r, y + r - k);
        ring.quadTo(x + r, y + r, x + r - k, y + r);
        ring.lineTo(x - r + k, y + r);
        ring.quadTo(x - r, y + r, x - r, y + r - k);
        ring.lineTo(x - r, y - r + k);
        ring.quadTo(x - r, y - r, x - r + k, y - r);
        ring.close();
        around = new PathMeasure(ring, false);
        up = Look.raised(Look.FACE, edge);
        pushed = Look.pushed(0xff1b1e27, edge);
        for (Drawable d : new Drawable[]{up, pushed})
            d.setBounds(Math.round(x - 88 * u), Math.round(y - 88 * u), Math.round(x + 88 * u), Math.round(y + 88 * u));
        setFocusable(true);
        setContentDescription("Connect to the bar");
        // a screen reader or keyboard "click" connects at once; a finger has to hold (onTouchEvent)
        setOnClickListener(v -> { if (state == IDLE) onHeld.run(); });
    }

    void set(int s) {
        since = SystemClock.uptimeMillis();
        full = since + (long) ((1 - held) * HOLD_MS);
        held = s == IDLE ? 0 : state == DONE ? 1 : held;   // a committed bar never goes back (state: the old one, below)
        state = s;
        down = false;
        animate().scaleX(1).scaleY(1).setStartDelay(0).setDuration(160);
        setContentDescription(s == IDLE ? "Connect to the bar" : s == BUSY ? "Connecting" : "Connected");
        invalidate();
    }

    /** How much of the 1 s animation is still to run; Main.reveal() waits for it. By the clock: the button may be covered. */
    long left() { return state == BUSY ? Math.max(0, full - SystemClock.uptimeMillis()) : 0; }

    @Override protected void onMeasure(int w, int h) { setMeasuredDimension(Math.round(280 * u), Math.round(252 * u)); }

    @Override public boolean onTouchEvent(MotionEvent e) {
        if (state != IDLE) return false;
        boolean inside = Math.abs(e.getX() - getWidth() / 2f) < 108 * u && Math.abs(e.getY() - 104 * u) < 108 * u;
        int a = e.getActionMasked();
        if (a == MotionEvent.ACTION_DOWN) {
            if (!inside) return false;
            down = true;
            held = 0;   // two quick light presses must not add up to a hold
            pressed = SystemClock.uptimeMillis();
            last = SystemClock.uptimeMillis();
            getParent().requestDisallowInterceptTouchEvent(true);
            animate().scaleX(.97f).scaleY(.97f).setStartDelay(0).setDuration(90);
        } else if (down && (a != MotionEvent.ACTION_MOVE || !inside)) {
            down = false;
            animate().scaleX(1).scaleY(1).setStartDelay(0).setDuration(160);
        }
        invalidate();
        return true;
    }

    @Override protected void onDraw(Canvas c) {
        long now = SystemClock.uptimeMillis(), dt = Math.min(64, now - last);
        last = now;
        // the hold is timed here, not by an animator: it must still take HOLD_MS with system animations off
        // at a quarter onHeld runs (connecting starts), and the bar finishes filling by itself (BUSY)
        if (down || state == BUSY) held = Math.min(1, held + dt / (float) HOLD_MS);
        else held = Math.max(0, held - dt / 200f);
        if (down && held >= .25f) {
            down = false;
            android.util.Log.i("ledbar", "hold fired after " + (now - pressed) + " ms");
            performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
            post(onHeld);
        }
        boolean motion = ValueAnimator.areAnimatorsEnabled();
        float t = motion ? (now - since) / 1000f : 0, cx = getWidth() / 2f, cy = 104 * u;

        (down ? pushed : up).draw(c);
        stroke(TRACK, 8);
        c.drawPath(ring, paint);
        float len = around.getLength();
        part.rewind();
        around.getSegment(0, state == DONE ? len : held * len, part, true);
        stroke(Look.AMBER, 8);
        c.drawPath(part, paint);

        // Bluetooth sign: pulses while connecting
        stroke(Look.INK, 8);
        if (state == BUSY && motion) paint.setAlpha(128 + (int) (127 * Math.cos(t * 5)));
        float top = cy - 56 * u, h = 68 * u, half = 19 * u;
        path.rewind();
        path.moveTo(cx - half, top + h / 4);
        path.lineTo(cx + half, top + h * 3 / 4);
        path.lineTo(cx, top + h);
        path.lineTo(cx, top);
        path.lineTo(cx + half, top + h / 4);
        path.lineTo(cx - half, top + h * 3 / 4);
        c.drawPath(path, paint);
        paint.setAlpha(255);
        fill(Look.INK);
        paint.setTextAlign(Paint.Align.CENTER);
        paint.setTextSize(17 * u);
        paint.setFakeBoldText(true);
        c.drawText(state == IDLE ? "Hold to connect" : state == BUSY ? "Connecting" : "Connected", cx, cy + 42 * u, paint);
        paint.setFakeBoldText(false);

        // the little bar: fills from the middle while held, sweeps while connecting, stays full when connected
        float head = (float) (1 - Math.cos(t * 3.2)) / 2 * (LEDS - 1);
        for (int i = 0; i < LEDS; i++) {
            float x = cx + (i - (LEDS - 1) / 2f) * 22 * u;
            float on = state == DONE ? 1
                    : Math.max(0, Math.min(1, held * (LEDS / 2 + .5f) - Math.abs(i - (LEDS - 1) / 2f)));
            // connecting: a brighter spot sweeps over the lit ones, none of them goes out
            if (state == BUSY && motion) on *= .55f + .45f * Math.max(0, 1 - Math.abs(i - head) / 2.5f);
            fill(mix(DARK, i < LEDS / 2 ? Look.INK : Look.AMBER, on));
            c.drawRoundRect(x - 8.5f * u, 232 * u, x + 8.5f * u, 244 * u, 3 * u, 3 * u, paint);
        }
        if (down || (state == IDLE && held > 0) || (state == BUSY && (motion || held < 1))) postInvalidateOnAnimation();
    }

    private void fill(int color) { paint.setStyle(Paint.Style.FILL); paint.setColor(color); }

    private void stroke(int color, float width) {
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeCap(Paint.Cap.ROUND);
        paint.setStrokeJoin(Paint.Join.ROUND);
        paint.setStrokeWidth(width * u);
        paint.setColor(color);
    }

    private static int mix(int a, int b, float t) {
        int out = 0xff000000;
        for (int s = 0; s <= 16; s += 8) out |= Math.round(((a >> s) & 255) + (((b >> s) & 255) - ((a >> s) & 255)) * t) << s;
        return out;
    }
}
