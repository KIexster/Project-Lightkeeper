package lightkeeper.android;

import android.content.Context;
import android.graphics.*;
import android.view.*;

/** The bar at the bottom of the first screen: Play, Mods, Settings. */
final class TabsView extends View {
    interface Turner { void turn(int to); }
    static final int HEIGHT = 64;
    private static final String[] NAMES = { "Play", "Mods", "Settings" };
    private final Turner turner;
    private final float s;
    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG), line = new Paint(Paint.ANTI_ALIAS_FLAG), ink = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path();
    private final RectF box = new RectF();
    private int page, down = -1;

    TabsView(Context c, float scale, Turner t) {
        super(c);
        s = scale;
        turner = t;
        line.setStyle(Paint.Style.STROKE);
        line.setStrokeWidth(2 * s);
        ink.setTextSize(12 * s);
        ink.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        ink.setTextAlign(Paint.Align.CENTER);
    }
    int page() { return page; }
    void set(int to) { page = to; setContentDescription(NAMES[to]); invalidate(); }

    @Override protected void onDraw(Canvas c) {
        float w = getWidth() / 3f;
        fill.setColor(0xFF101A2C);
        c.drawRect(0, 0, getWidth(), getHeight(), fill);
        for (int i = 0; i < 3; i++) {
            float x = w * i + w / 2, y = 24 * s;
            boolean on = i == page;
            if (on || i == down) { fill.setColor(on ? 0xFF25375A : 0xFF18243B); box.set(x - 30 * s, y - 15 * s, x + 30 * s, y + 15 * s); c.drawRoundRect(box, 15 * s, 15 * s, fill); }
            int colour = on ? i == 1 ? MenuView.GOLD : MenuView.TEXT : MenuView.MUTED;
            fill.setColor(colour);
            line.setColor(colour);
            path.reset();
            if (i == 0) {
                path.moveTo(x - 5 * s, y - 8 * s);
                path.lineTo(x + 8 * s, y);
                path.lineTo(x - 5 * s, y + 8 * s);
                path.close();
                c.drawPath(path, fill);
            } else if (i == 1) {  // the star of the button in the game
                for (int k = 0; k < 8; k++) {
                    double a = Math.PI * k / 4 - Math.PI / 2;
                    float d = (k % 2 == 0 ? 10 : 3.4f) * s, px = x + d * (float) Math.cos(a), py = y + d * (float) Math.sin(a);
                    if (k == 0) path.moveTo(px, py); else path.lineTo(px, py);
                }
                path.close();
                c.drawPath(path, fill);
            } else for (int k = 0; k < 3; k++) {  // three sliders
                float ly = y + (k - 1) * 6 * s, knob = x + (k == 1 ? -4 : 4) * s;
                c.drawLine(x - 9 * s, ly, x + 9 * s, ly, line);
                c.drawCircle(knob, ly, 2.8f * s, fill);
            }
            ink.setColor(on ? MenuView.TEXT : MenuView.MUTED);
            c.drawText(NAMES[i], x, 54 * s, ink);
        }
    }
    @Override public boolean onTouchEvent(MotionEvent e) {
        int at = Math.max(0, Math.min(2, (int) (e.getX() * 3 / Math.max(1, getWidth()))));
        switch (e.getActionMasked()) {
        case MotionEvent.ACTION_DOWN: down = at; break;
        case MotionEvent.ACTION_UP: if (down == at) turner.turn(at); down = -1; break;
        case MotionEvent.ACTION_CANCEL: down = -1; break;
        }
        invalidate();
        return true;
    }
}
