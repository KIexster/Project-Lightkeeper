package lightkeeper.android;

import android.app.Activity;
import android.content.*;
import android.graphics.*;
import android.util.DisplayMetrics;
import android.view.*;
import java.io.*;
import java.net.*;
import java.util.*;

/**
 * What Lightkeeper shows over the game: the button that opens the mod menu, the menu, the line with the position, and the buttons for flying.
 * Each is a small window of its own on top of the game's, because the game's window belongs to the engine alone (NativeActivity). None of them
 * takes the focus, and next to them the game gets every touch as always.
 */
final class Overlay implements MenuView.Player {
    interface Asker {
        /** Lets the player type into the search line. */
        void ask(String now);
        /** For the log. */
        void note(String what);
    }

    private final Activity game;
    private final Asker asker;
    private final WindowManager windows;
    private final SharedPreferences kept;
    private final float s;
    private final int width, height;  // of the screen, in pixels
    private final ButtonView button;
    private final MenuView menu;
    private final HudView hud;
    private final PadView pad;
    private final Map<View, WindowManager.LayoutParams> shown = new HashMap<>();
    private final android.os.Handler later = new android.os.Handler(android.os.Looper.getMainLooper());
    private boolean open, playing, star = true;  // star: whether the button is there

    Overlay(Activity a, Asker k) {
        game = a;
        asker = k;
        windows = a.getWindowManager();
        kept = a.getSharedPreferences("overlay", Context.MODE_PRIVATE);
        DisplayMetrics m = new DisplayMetrics();
        windows.getDefaultDisplay().getRealMetrics(m);
        width = Math.max(m.widthPixels, m.heightPixels);
        height = Math.min(m.widthPixels, m.heightPixels);
        s = Math.min(m.density, height / 360f);  // the menu has to fit
        button = new ButtonView(a, s);
        menu = new MenuView(a, s, this, false);
        hud = new HudView(a, s);
        pad = new PadView(a, s);
    }

    // ---- windows ----
    private int px(float units) { return Math.round(units * s); }
    private void show(View v, int x, int y, int w, int h, boolean touch) {
        if (shown.containsKey(v)) return;
        int flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL | WindowManager.LayoutParams.FLAG_SPLIT_TOUCH |
            WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN | WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS | WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED;
        if (!touch) flags |= WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE;
        WindowManager.LayoutParams p = new WindowManager.LayoutParams(w, h, WindowManager.LayoutParams.TYPE_APPLICATION_PANEL, flags, PixelFormat.TRANSLUCENT);
        p.gravity = Gravity.TOP | Gravity.LEFT;
        p.x = x;
        p.y = y;
        p.token = game.getWindow().getDecorView().getWindowToken();
        p.setTitle("Lightkeeper");
        try { p.getClass().getField("layoutInDisplayCutoutMode").setInt(p, android.os.Build.VERSION.SDK_INT >= 30 ? 3 : 1); } catch (ReflectiveOperationException e) { /* before Android 9 */ }
        if (p.token == null) return;  // the game's window is not there yet, or no longer
        try { windows.addView(v, p); shown.put(v, p); } catch (RuntimeException e) { asker.note(v.getClass().getSimpleName() + ": " + e); }
    }
    private void hide(View v) {
        if (shown.remove(v) == null) return;
        try { windows.removeViewImmediate(v); } catch (RuntimeException e) { /* gone with the game's window */ }
    }
    private void arrange() {
        if (playing && !open && star) show(button, buttonX(kept.getInt("x", px(83))), buttonY(kept.getInt("y", px(8))), px(ButtonView.SIZE), px(ButtonView.SIZE), true); else hide(button);
        if (open) show(menu, px(44), px(8), px(MenuView.WIDTH), Math.min(height - px(16), px(560)), true); else hide(menu);
        if (playing && !open && !hud.text.isEmpty()) show(hud, (width - px(HudView.WIDTH)) / 2, height - px(30), px(HudView.WIDTH), px(24), false); else hide(hud);
        boolean fly = playing && !open && pad.flying;
        if (fly) show(pad, width - px(PadView.WIDTH + 14), px(116), px(PadView.WIDTH), px(PadView.HEIGHT), true);
        else if (shown.containsKey(pad)) { pad.release(); hide(pad); }
    }
    private int buttonX(int x) { return Math.max(0, Math.min(x, width - px(ButtonView.SIZE))); }
    private int buttonY(int y) { return Math.max(0, Math.min(y, height - px(ButtonView.SIZE))); }
    /** The game is on the screen, or no longer. */
    void run(boolean on) {
        if (on) { if (courier == null) { courier = new Courier(); courier.start(); } arrange(); return; }
        pad.release();
        if (courier != null) { courier.over = true; courier.wake(); courier = null; }
        for (View v : new ArrayList<>(shown.keySet())) hide(v);
        playing = false;  // until the server has answered again
    }

    // ---- the player ----
    @Override public void tell(String id, String v) { Courier c = courier; if (c != null) c.send(id, v); }
    @Override public void close() { open(false); }
    private void open(final boolean on) {  // not at once: a window must not go while its own touch is still being dealt with
        later.post(new Runnable() { @Override public void run() { open = on; arrange(); } });
    }
    @Override public void search(String now) { asker.ask(now); }
    void searched(String t) { menu.search(t); }
    private void take(MenuView.Model m) {
        playing = m.playing();
        if (!playing) open = false;
        menu.take(m);
        star = m.row("star") == null || m.on("star");
        said = m.hud;
        if (m.on("g_show") != counting) { counting = !counting; rate = ""; counted = 0; later.removeCallbacks(count); if (counting) later.post(count); }
        hud.set(line());
        pad.set(m.on("fly") || m.on("noclip"), m.on("fast"));
        arrange();
    }

    // ---- frames per second ----
    private String said = "", rate = "";
    private boolean counting;
    private int frames;
    private long counted;
    private String line() { return rate.isEmpty() || said.isEmpty() ? rate + said : rate + "    " + said; }
    private final Runnable count = new Runnable() { @Override public void run() {
        if (!counting || courier == null) { counted = 0; counting = false; rate = ""; return; }
        int f = Boot.frames();
        long now = android.os.SystemClock.uptimeMillis();
        if (counted > 0 && now > counted) { rate = Math.round((f - frames) * 1000f / (now - counted)) + " fps"; hud.set(line()); arrange(); }
        frames = f;
        counted = now;
        later.postDelayed(this, 1000);
    } };

    // ---- the server ----
    private Courier courier;
    private final class Courier extends Thread {
        private final List<String[]> out = new ArrayList<>();
        volatile boolean over;
        Courier() { super("menu"); setDaemon(true); }
        synchronized void send(String id, String v) {
            int n = out.size();
            if (n > 0 && !v.equals("press") && out.get(n - 1)[0].equals(id) && !id.equals("lift")) out.remove(n - 1);  // the last value of a slider is enough
            if (n < 64) out.add(new String[] { id, v });
            notify();
        }
        synchronized void wake() { notify(); }
        private synchronized String[] next(long wait) {
            if (out.isEmpty() && !over) try { wait(wait); } catch (InterruptedException e) { /* all the same */ }
            return out.isEmpty() ? null : out.remove(0);
        }
        @Override public void run() {
            boolean there = false;
            while (!over || !out.isEmpty()) {
                String[] what = next(!there ? 1000 : open ? 200 : 400);
                String answer = Overlay.get("/mods" + (what == null ? "" : "?set=" + what[0] + "&v=" + what[1]));
                if (answer == null) { there = false; if (over) return; continue; }
                final MenuView.Model m = MenuView.parse(answer);
                there = m.playing();
                if (!over) game.runOnUiThread(new Runnable() { @Override public void run() { if (!over) take(m); } });
            }
        }
    }
    /** A page of the server on this phone, or null. */
    static String get(String path) {
        try (Socket k = new Socket()) {
            k.connect(new InetSocketAddress("127.0.0.1", Server.PORT), 1000);
            k.setSoTimeout(4000);
            k.getOutputStream().write(("DRLOADER drloader.local 80\nGET " + path + " HTTP/1.1\r\nHost: drloader.local\r\nConnection: close\r\n\r\n").getBytes("UTF-8"));
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            byte[] c = new byte[16384];
            InputStream in = k.getInputStream();
            for (int n; (n = in.read(c)) > 0; ) b.write(c, 0, n);
            String t = b.toString("UTF-8");
            int at = t.indexOf("\r\n\r\n");
            return at > 0 && t.startsWith("HTTP/1.1 200") ? t.substring(at + 4) : null;
        } catch (IOException e) { return null; }
    }

    // ---- the button: a tap opens the menu, and it can be dragged to where it is not in the way ----
    private final class ButtonView extends View {
        static final int SIZE = 44;
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path star = new Path();
        private final float s;
        private float x0, y0;
        private int wx, wy;
        private boolean moved, down;
        ButtonView(Context c, float scale) {
            super(c);
            s = scale;
            float m = SIZE / 2f, r = 12.5f, k = 3.1f;
            for (int i = 0; i < 8; i++) {
                double a = Math.PI * i / 4 - Math.PI / 2;
                float d = i % 2 == 0 ? r : k * 1.41f, x = (m + d * (float) Math.cos(a)) * s, y = (m + d * (float) Math.sin(a)) * s;
                if (i == 0) star.moveTo(x, y); else star.lineTo(x, y);
            }
            star.close();
        }
        @Override protected void onDraw(Canvas c) {
            float m = SIZE / 2f * s;
            p.setStyle(Paint.Style.FILL);
            p.setColor(down ? 0xE025375A : 0xB00B1220);
            c.drawCircle(m, m, 18 * s, p);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(1.5f * s);
            p.setColor(0xCCFFFFFF);
            c.drawCircle(m, m, 18 * s, p);
            p.setStyle(Paint.Style.FILL);
            p.setColor(MenuView.GOLD);
            c.drawPath(star, p);
        }
        @Override public boolean onTouchEvent(MotionEvent e) {
            WindowManager.LayoutParams w = shown.get(this);
            if (w == null) return true;
            switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN: x0 = e.getRawX(); y0 = e.getRawY(); wx = w.x; wy = w.y; moved = false; down = true; break;
            case MotionEvent.ACTION_MOVE:
                float dx = e.getRawX() - x0, dy = e.getRawY() - y0;
                if (!moved && Math.abs(dx) < 10 * s && Math.abs(dy) < 10 * s) break;
                moved = true;
                w.x = buttonX(Math.round(wx + dx));
                w.y = buttonY(Math.round(wy + dy));
                windows.updateViewLayout(this, w);
                break;
            case MotionEvent.ACTION_UP:
                down = false;
                if (moved) kept.edit().putInt("x", w.x).putInt("y", w.y).apply(); else open(true);
                break;
            case MotionEvent.ACTION_CANCEL: down = false; break;
            }
            invalidate();
            return true;
        }
    }

    // ---- the line at the bottom: the position, what is on, and short messages ----
    private static final class HudView extends View {
        static final int WIDTH = 620;
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final float s;
        String text = "";
        HudView(Context c, float scale) {
            super(c);
            s = scale;
            p.setTextSize(12 * s);
            p.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
            p.setTextAlign(Paint.Align.CENTER);
        }
        void set(String t) { if (!t.equals(text)) { text = t; invalidate(); } }
        @Override protected void onDraw(Canvas c) {
            if (text.isEmpty()) return;
            float w = Math.min(getWidth(), p.measureText(text) + 20 * s), m = getWidth() / 2f, h = getHeight();
            p.setColor(0x9005080F);
            c.drawRoundRect(new RectF(m - w / 2, 0, m + w / 2, h), 7 * s, 7 * s, p);
            p.setColor(MenuView.TEXT);
            c.drawText(text, m, h / 2 - (p.ascent() + p.descent()) / 2, p);
        }
    }

    // ---- flying: up and down while they are held, and a switch for three times as fast ----
    private final class PadView extends View {
        static final int WIDTH = 124, HEIGHT = 120;
        private final float[][] at = { { 94, 29 }, { 94, 91 }, { 30, 60 } };  // up, down, fast: the middles
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final float s;
        boolean flying;
        private boolean fast;
        private long fastUntil;  // what the server says is older than what the finger has done
        private int lift;
        PadView(Context c, float scale) { super(c); s = scale; }
        void set(boolean on, boolean quick) {
            flying = on;
            if (System.currentTimeMillis() > fastUntil && quick != fast) { fast = quick; invalidate(); }
        }
        void release() { lift(0); }
        private void lift(int to) {
            if (to == lift) return;
            lift = to;
            tell("lift", "" + to);
            invalidate();
        }
        private int which(float x, float y) {
            for (int i = 0; i < 3; i++) if (Math.hypot(x / s - at[i][0], y / s - at[i][1]) < 31) return i;
            return -1;
        }
        @Override protected void onDraw(Canvas c) {
            for (int i = 0; i < 3; i++) {
                boolean on = i == 0 ? lift > 0 : i == 1 ? lift < 0 : fast;
                float x = at[i][0] * s, y = at[i][1] * s, r = 27 * s;
                p.setStyle(Paint.Style.FILL);
                p.setColor(on ? 0xD0446FC4 : 0x800B1220);
                c.drawCircle(x, y, r, p);
                p.setStyle(Paint.Style.STROKE);
                p.setStrokeWidth(1.5f * s);
                p.setColor(0xB0FFFFFF);
                c.drawCircle(x, y, r, p);
                p.setStyle(Paint.Style.FILL);
                p.setColor(0xFFFFFFFF);
                if (i == 2) {
                    p.setTextSize(17 * s);
                    p.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
                    p.setTextAlign(Paint.Align.CENTER);
                    c.drawText("3×", x, y - (p.ascent() + p.descent()) / 2, p);
                    continue;
                }
                float d = i == 0 ? -1 : 1;
                Path t = new Path();
                t.moveTo(x, y + 9 * d * s);
                t.lineTo(x - 11 * s, y - 7 * d * s);
                t.lineTo(x + 11 * s, y - 7 * d * s);
                t.close();
                c.drawPath(t, p);
            }
        }
        @Override public boolean onTouchEvent(MotionEvent e) {
            int a = e.getActionMasked(), gone = a == MotionEvent.ACTION_UP || a == MotionEvent.ACTION_POINTER_UP ? e.getActionIndex() : -1, to = 0;
            if (a == MotionEvent.ACTION_DOWN || a == MotionEvent.ACTION_POINTER_DOWN) {
                if (which(e.getX(e.getActionIndex()), e.getY(e.getActionIndex())) == 2) {
                    fast = !fast;
                    fastUntil = System.currentTimeMillis() + 900;
                    tell("fast", fast ? "1" : "0");
                    invalidate();
                }
            }
            if (a != MotionEvent.ACTION_CANCEL)
                for (int i = 0; i < e.getPointerCount(); i++) { if (i == gone) continue; int k = which(e.getX(i), e.getY(i)); if (k == 0) to = 1; else if (k == 1) to = -1; }
            lift(to);
            return true;
        }
    }
}
