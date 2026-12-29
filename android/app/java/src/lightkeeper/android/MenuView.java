package lightkeeper.android;

import android.content.Context;
import android.graphics.*;
import android.os.SystemClock;
import android.view.*;
import java.util.*;

/**
 * The mod menu, as loader/src/menu.c draws it on a PC, but for fingers. The server says what is in it, as lines of text (server/mods.py):
 *   page|Name   head|Text   note|Text   info|id|Label|Text   toggle|id|Label|0 or 1|Hint   button|id|Label|Hint
 *   slider|id|Label|value|from|to|step|unit   search|Hint   go|id|Label|Hint   hud|Text   say|number|Text
 *   choice|id|Label|number|Name;Name;...|Hint (only on a phone)
 * The pages Mods and Settings of the app are one of these as well, without the head and the tabs (Pages.java).
 */
final class MenuView extends View {
    interface Player { void tell(String id, String v); void close(); void search(String now); }

    // ---- what is in the menu ----
    static final int HEAD = 0, NOTE = 1, INFO = 2, TOGGLE = 3, BUTTON = 4, SLIDER = 5, SEARCH = 6, GO = 7, CHOICE = 8;
    private static final List<String> KINDS = Arrays.asList("head", "note", "info", "toggle", "button", "slider", "search", "go", "choice");
    static final class Row { int kind, page; String id = "", label = "", hint = "", unit = ""; float v, lo, hi, step; List<String> lines; String[] names; }
    static final class Model {
        final List<String> pages = new ArrayList<>();
        final List<Row> rows = new ArrayList<>();
        String hud = "", say = "";
        int said;
        /** There is somebody in the game: before that the server only has a note. */
        boolean playing() { return pages.size() > 1; }
        Row row(String id) { for (Row r : rows) if (r.id.equals(id)) return r; return null; }
        boolean on(String id) { Row r = row(id); return r != null && r.v != 0; }
    }
    private static float number(String s) { try { return Float.parseFloat(s); } catch (NumberFormatException e) { return 0; } }
    static Model parse(String text) {
        Model m = new Model();
        for (String line : text.split("\n")) {
            String[] f = Arrays.copyOf(line.split("\\|", -1), 9);
            for (int i = 0; i < 9; i++) if (f[i] == null) f[i] = "";
            if (f[0].equals("page")) { m.pages.add(f[1]); continue; }
            if (f[0].equals("hud")) { m.hud = f[1]; continue; }
            if (f[0].equals("say")) { m.said = (int) number(f[1]); m.say = f[2]; continue; }
            Row r = new Row();
            r.kind = KINDS.indexOf(f[0]);
            r.page = m.pages.size() - 1;
            if (r.kind < 0 || r.page < 0) continue;
            m.rows.add(r);
            if (r.kind == HEAD || r.kind == NOTE || r.kind == SEARCH) { r.label = f[1]; continue; }
            r.id = f[1];
            r.label = f[2];
            if (r.kind == TOGGLE) { r.v = number(f[3]); r.hint = f[4]; }
            else if (r.kind == SLIDER) { r.v = number(f[3]); r.lo = number(f[4]); r.hi = number(f[5]); r.step = number(f[6]); r.unit = f[7]; }
            else if (r.kind == CHOICE) { r.v = number(f[3]); r.names = f[4].split(";"); r.hint = f[5]; }
            else r.hint = f[3];
        }
        return m;
    }

    // ---- the picture ----
    static final int WIDTH = 400;  // in units of a density-independent pixel, as all below
    private static final int SIDE = 14;
    private final int TOP, TABS;  // the head with the name, and the names of the pages
    static final int TEXT = 0xFFF0F3F8, MUTED = 0xFFA3B0C6, BLUE = 0xFF6F9BEA, CONTROL = 0xFF15223D, BORDER = 0xFF1E2D4B, GOLD = 0xFFFFD27A, BACK = 0xF205080F, EDGE = 0xFF2A4270;
    private final Player player;
    private final float s;
    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG), line = new Paint(Paint.ANTI_ALIAS_FLAG), ink = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF box = new RectF();
    private final Typeface plain = Typeface.create("sans-serif", Typeface.NORMAL), strong = Typeface.create("sans-serif-medium", Typeface.NORMAL);
    private Model model = new Model();
    private int page;
    private float scroll, full;
    private String search = "";
    private String toast = "";
    private long toastUntil;
    private int said = -1;
    private static final class Mine { float v; long until; }
    private final Map<String, Mine> mine = new HashMap<>();  // what the player has just changed: the server may not know yet

    MenuView(Context c, float scale, Player p, boolean bare) {
        super(c);
        TOP = bare ? 0 : 44;
        TABS = bare ? 0 : 38;
        s = scale;
        player = p;
        line.setStyle(Paint.Style.STROKE);
        line.setStrokeWidth(Math.max(1, s));
    }
    private void round(Canvas c, float x, float y, float w, float h, float r, int colour, int edge) {
        box.set(x * s, y * s, (x + w) * s, (y + h) * s);
        if (colour != 0) { fill.setColor(colour); c.drawRoundRect(box, r * s, r * s, fill); }
        if (edge != 0) { line.setColor(edge); box.inset(s / 2, s / 2); c.drawRoundRect(box, r * s, r * s, line); }
    }
    private void dot(Canvas c, float x, float y, float d, int colour) { fill.setColor(colour); c.drawCircle(x * s, y * s, d / 2 * s, fill); }
    private void font(float size, boolean bold) { ink.setTextSize(size * s); ink.setTypeface(bold ? strong : plain); }
    private String fit(String t, float w) {
        if (ink.measureText(t) <= w * s) return t;
        int lo = 0, hi = t.length();
        while (lo < hi) { int m = (lo + hi + 1) / 2; if (ink.measureText(t.substring(0, m) + "…") <= w * s) lo = m; else hi = m - 1; }
        return t.substring(0, lo).trim() + "…";
    }
    /** align: 0 left, 1 middle, 2 right; in the middle of the height */
    private float text(Canvas c, String t, float x, float y, float w, float h, float size, boolean bold, int colour, int align) {
        if (t.isEmpty()) return 0;
        font(size, bold);
        t = fit(t, w);
        ink.setColor(colour);
        ink.setTextAlign(align == 0 ? Paint.Align.LEFT : align == 1 ? Paint.Align.CENTER : Paint.Align.RIGHT);
        c.drawText(t, (x + (align == 0 ? 0 : align == 1 ? w / 2 : w)) * s, (y + h / 2) * s - (ink.ascent() + ink.descent()) / 2, ink);
        return ink.measureText(t) / s;
    }
    private float wide() { return getWidth() / s; }
    private float high() { return getHeight() / s; }
    private float bodyTop() { return TOP + TABS; }
    private float bodyHeight() { return high() - bodyTop() - 6; }

    private List<String> wrap(Row r) {
        if (r.lines != null) return r.lines;
        r.lines = new ArrayList<>();
        font(12, false);
        StringBuilder now = new StringBuilder();
        for (String word : r.label.split(" ")) {
            if (now.length() > 0 && ink.measureText(now + " " + word) > (wide() - 2 * SIDE - 16) * s) { r.lines.add(now.toString()); now.setLength(0); }
            if (now.length() > 0) now.append(' ');
            now.append(word);
        }
        r.lines.add(now.toString());
        return r.lines;
    }
    private float height(Row r) {
        switch (r.kind) {
        case HEAD: return 32;
        case NOTE: return 10 + 16 * wrap(r).size();
        case INFO: return 30;
        case TOGGLE: return r.hint.isEmpty() ? 46 : 54;
        case SLIDER: return 66;
        case CHOICE: return r.hint.isEmpty() ? 72 : 88;
        default: return 48;
        }
    }
    private static boolean has(String t, String part) { return t.toLowerCase(Locale.ROOT).contains(part.toLowerCase(Locale.ROOT)); }
    private List<Row> shown() {
        List<Row> out = new ArrayList<>();
        Row head = null;
        for (Row r : model.rows) {
            if (r.page != page) continue;
            if (search.isEmpty() || r.kind != HEAD && r.kind != GO) { out.add(r); continue; }
            if (r.kind == HEAD) { head = r; continue; }  // only if one of its rows is there
            if (!has(r.label, search) && !has(r.hint, search)) continue;
            if (head != null) { out.add(head); head = null; }
            out.add(r);
        }
        return out;
    }
    private String value(Row r) { return String.format(Locale.US, r.step >= 1 ? "%.0f" : r.step >= .1f ? "%.1f" : "%.2f", r.v) + r.unit; }

    @Override protected void onDraw(Canvas c) {
        float w = wide(), h = high();
        if (TOP > 0 && !head(c, w, h)) return;
        float top = bodyTop(), body = bodyHeight();
        glide(body);
        c.save();
        c.clipRect(0, top * s, w * s, (top + body) * s);
        List<Row> rows = shown();
        full = 14;
        float y = top + 6 - scroll;
        for (Row r : rows) {
            float rh = height(r);
            if (y + rh > top && y < top + body) draw(c, r, SIDE, y, w - 2 * SIDE, rh);
            y += rh;
            full += rh;
        }
        c.restore();
        if (full > body) {
            float bar = Math.max(24, body * body / full);
            round(c, w - 7, top + 2 + (body - 4 - bar) * scroll / (full - body), 3.5f, bar, 1.75f, 0xFF33466E, 0);
        }
        if (SystemClock.uptimeMillis() < toastUntil) {
            font(13, true);
            float tw = Math.min(w - 40, ink.measureText(toast) / s + 28);
            round(c, (w - tw) / 2, h - 42, tw, 30, 15, 0xFF0C172C, GOLD);
            text(c, toast, (w - tw) / 2 + 12, h - 42, tw - 24, 30, 13, true, GOLD, 1);
        }
    }
    /** The name, the cross and the tabs. False: the server has not answered yet. */
    private boolean head(Canvas c, float w, float h) {
        round(c, 0, 0, w, h, 14, BACK, EDGE);
        float n = text(c, "LIGHTKEEPER", SIDE + 2, 0, 200, TOP, 16, true, TEXT, 0);
        text(c, "MOD MENU", SIDE + 12 + n, 1, 120, TOP, 11, true, BLUE, 0);
        line.setColor(MUTED);
        float x = w - 24, y = TOP / 2f, d = 6;
        line.setStrokeWidth(2 * s);
        c.drawLine((x - d) * s, (y - d) * s, (x + d) * s, (y + d) * s, line);
        c.drawLine((x - d) * s, (y + d) * s, (x + d) * s, (y - d) * s, line);
        line.setStrokeWidth(Math.max(1, s));
        if (model.pages.isEmpty()) { text(c, "Waiting for the offline server…", 0, 0, w, h, 14, false, MUTED, 1); return false; }
        float[] at = tabs();
        for (int k = 0; k < model.pages.size(); k++) {
            text(c, model.pages.get(k), at[k], TOP, at[k + 1] - at[k], TABS - 4, 13, true, k == page ? TEXT : MUTED, 1);
            if (k == page) round(c, at[k] + 9, TOP + TABS - 5, at[k + 1] - at[k] - 18, 3, 1.5f, BLUE, 0);
        }
        round(c, 1, bodyTop() - 1, w - 2, 1, 0, BORDER, 0);
        return true;
    }
    private void draw(Canvas c, Row r, float x, float y, float w, float h) {
        boolean down = r == pressed;
        switch (r.kind) {
        case HEAD: text(c, r.label.toUpperCase(Locale.ROOT), x + 2, y + 9, w, h - 11, 11, true, BLUE, 0); break;
        case NOTE: { float at = y + 5; for (String t : wrap(r)) { text(c, t, x + 8, at, w - 14, 16, 12, false, MUTED, 0); at += 16; } break; }
        case INFO:
            text(c, r.label, x + 8, y, 100, h, 13, false, MUTED, 0);
            text(c, r.hint, x + 100, y, w - 108, h, 13, true, TEXT, 2);
            break;
        case TOGGLE: {
            if (down) round(c, x, y + 2, w, h - 4, 8, 0xFF111C33, 0);
            boolean two = !r.hint.isEmpty(), on = r.v != 0;
            text(c, r.label, x + 8, two ? y + 6 : y, w - 74, two ? 24 : h, 14.5f, true, TEXT, 0);
            if (two) text(c, r.hint, x + 8, y + 29, w - 74, 16, 11.5f, false, MUTED, 0);
            float tx = x + w - 54, ty = y + h / 2;
            round(c, tx, ty - 13, 48, 26, 13, on ? BLUE : CONTROL, on ? 0 : 0xFF33466E);
            dot(c, on ? tx + 35 : tx + 13, ty, 18, on ? 0xFFFFFFFF : MUTED);
            break;
        }
        case BUTTON:
            round(c, x, y + 4, w, h - 8, 8, down ? 0xFF25375A : CONTROL, down ? BLUE : BORDER);
            text(c, r.label, x + 12, y, r.hint.isEmpty() ? w - 24 : w - 130, h, 14, true, TEXT, r.hint.isEmpty() ? 1 : 0);
            text(c, r.hint, x + w - 120, y, 108, h, 12, false, MUTED, 2);
            break;
        case SLIDER: {
            text(c, r.label, x + 8, y + 4, w - 110, 28, 14.5f, true, TEXT, 0);
            text(c, value(r), x + w - 108, y + 4, 100, 28, 14, true, BLUE, 2);
            float at = r.hi > r.lo ? Math.max(0, Math.min(1, (r.v - r.lo) / (r.hi - r.lo))) : 0, tx = x + 14, tw = w - 28, ty = y + 45;
            round(c, tx, ty - 3, tw, 6, 3, CONTROL, 0);
            if (at > .01f) round(c, tx, ty - 3, Math.max(6, tw * at), 6, 3, BLUE, 0);
            dot(c, tx + tw * at, ty, down ? 26 : 20, 0xFFFFFFFF);
            break;
        }
        case CHOICE: {
            text(c, r.label, x + 8, y + 6, w - 16, 24, 14.5f, true, TEXT, 0);
            text(c, r.hint, x + 8, y + 29, w - 16, 16, 11.5f, false, MUTED, 0);
            float ty = y + h - CHIPS - 6;
            round(c, x, ty, w, CHIPS, 8, CONTROL, BORDER);
            float[] at = spread(Arrays.asList(r.names), 12, w - 4);
            for (int k = 0; k < r.names.length; k++) {
                boolean on = k == Math.round(r.v);
                if (on) round(c, x + 2 + at[k], ty + 2, at[k + 1] - at[k], CHIPS - 4, 6, BLUE, 0);
                text(c, r.names[k], x + 2 + at[k], ty, at[k + 1] - at[k], CHIPS, 12, on, on ? 0xFFFFFFFF : MUTED, 1);
            }
            break;
        }
        case SEARCH:
            round(c, x, y + 4, w, h - 8, 8, 0xFF0C172C, search.isEmpty() ? BORDER : BLUE);
            text(c, search.isEmpty() ? r.label : search, x + 12, y, w - 90, h, 14, false, search.isEmpty() ? MUTED : TEXT, 0);
            if (!search.isEmpty()) text(c, "Clear", x + w - 72, y, 60, h, 13, true, BLUE, 2);
            break;
        case GO:
            if (down) round(c, x, y + 1, w, h - 2, 8, 0xFF111C33, 0);
            boolean two = !r.hint.isEmpty();
            text(c, r.label, x + 8, two ? y + 4 : y, w - 16, two ? 23 : h, 14, true, TEXT, 0);
            if (two) text(c, r.hint, x + 8, y + 26, w - 16, 16, 11.5f, false, MUTED, 0);
            break;
        }
    }
    private static final int CHIPS = 34;  // how high the names of a choice are
    /** Where each name begins if they share this width by their length; and where the last one ends. */
    private float[] spread(List<String> names, float size, float width) {
        int n = names.size();
        float[] at = new float[n + 1];
        float sum = 0;
        font(size, true);
        for (int k = 0; k < n; k++) sum += at[k + 1] = ink.measureText(names.get(k)) / s;
        float more = (width - sum) / n;
        for (int k = 0; k < n; k++) at[k + 1] += at[k] + more;
        return at;
    }
    private float[] tabs() {
        float[] at = spread(model.pages, 13, wide() - 12);
        for (int k = 0; k < at.length; k++) at[k] += 6;
        return at;
    }

    // ---- the finger ----
    private Row pressed;
    private float downX, downY, lastY, speed;  // in units, and units a second
    private long lastTime;
    private boolean scrolling, sliding, gliding;
    private void glide(float body) {
        long now = SystemClock.uptimeMillis();
        if (gliding) {
            float dt = Math.min(.05f, (now - lastTime) / 1000f);
            scroll += speed * dt;
            speed *= (float) Math.exp(-3.5 * dt);
            lastTime = now;
            if (Math.abs(speed) < 12 || scroll < 0 || scroll > full - body) gliding = false; else postInvalidateOnAnimation();
        }
        scroll = Math.max(0, Math.min(scroll, Math.max(0, full - body)));
    }
    private Row rowAt(float x, float y) {
        if (y < bodyTop() || y >= bodyTop() + bodyHeight()) return null;
        float at = bodyTop() + 6 - scroll;
        for (Row r : shown()) { float h = height(r); if (y >= at && y < at + h) return r.kind >= TOGGLE ? r : null; at += h; }
        return null;
    }
    /** A finger on one of the names of a choice. */
    private void choose(Row r, float x, float y) {
        float top = bodyTop() + 6 - scroll;
        for (Row q : shown()) { if (q == r) break; top += height(q); }
        if (y < top + height(r) - CHIPS - 10) return;  // on the text above
        float[] at = spread(Arrays.asList(r.names), 12, wide() - 2 * SIDE - 4);
        for (int k = 0; k < r.names.length; k++) if (x - SIDE - 2 >= at[k] && x - SIDE - 2 < at[k + 1] && k != Math.round(r.v)) { r.v = k; changed(r); return; }
    }
    private void slide(Row r, float x) {
        float at = Math.max(0, Math.min(1, (x - SIDE - 14) / (wide() - 2 * SIDE - 28)));
        float v = Math.max(r.lo, Math.min(r.hi, r.lo + Math.round(at * (r.hi - r.lo) / r.step) * r.step));
        if (Math.abs(v - r.v) >= r.step / 4) { r.v = v; changed(r); }
    }
    private void changed(Row r) {
        Mine m = new Mine();
        m.v = r.v;
        m.until = SystemClock.uptimeMillis() + 900;
        mine.put(r.id, m);
        player.tell(r.id, String.format(Locale.US, "%.3f", r.v));
    }
    private void turn(int to) { page = to; scroll = 0; gliding = false; pressed = null; search = ""; }
    private void tap(Row r, float x, float y) {
        switch (r.kind) {
        case TOGGLE: r.v = r.v == 0 ? 1 : 0; changed(r); break;
        case BUTTON: case GO: player.tell(r.id, "press"); break;
        case SLIDER: slide(r, x); break;
        case CHOICE: choose(r, x, y); break;
        case SEARCH: if (!search.isEmpty() && x > wide() - SIDE - 80) search(""); else player.search(search); break;
        }
    }
    @Override public boolean onTouchEvent(MotionEvent e) {
        float x = e.getX() / s, y = e.getY() / s;
        long now = SystemClock.uptimeMillis();
        switch (e.getActionMasked()) {
        case MotionEvent.ACTION_DOWN:
            downX = x;
            downY = lastY = y;
            lastTime = now;
            scrolling = sliding = false;
            pressed = gliding ? null : rowAt(x, y);  // a finger on a moving list only stops it
            gliding = false;
            speed = 0;
            break;
        case MotionEvent.ACTION_MOVE:
            if (!scrolling && !sliding && downY >= bodyTop()) {
                float dx = Math.abs(x - downX), dy = Math.abs(y - downY);
                if (pressed != null && pressed.kind == SLIDER && dx > 6 && dx > dy) sliding = true;
                else if (dy > 8) { scrolling = true; pressed = null; lastY = y; }
            }
            if (sliding && pressed != null) slide(pressed, x);
            if (scrolling) {
                scroll += lastY - y;
                float dt = (now - lastTime) / 1000f;
                if (dt > 0) speed = .6f * speed + .4f * (lastY - y) / dt;
                lastY = y;
                lastTime = now;
            }
            break;
        case MotionEvent.ACTION_UP:
            if (scrolling) { gliding = now - lastTime < 80 && Math.abs(speed) > 60; lastTime = now; }
            else if (!sliding) {
                if (downY < TOP) { if (downX > wide() - 52 && x > wide() - 60 && y < TOP + 10) player.close(); }
                else if (downY < bodyTop()) { float[] at = tabs(); for (int k = 0; k < model.pages.size(); k++) if (x >= at[k] && x < at[k + 1]) turn(k); }
                else if (pressed != null && Math.abs(x - downX) < 24) tap(pressed, x, y);
            }
            pressed = null;
            sliding = scrolling = false;
            break;
        case MotionEvent.ACTION_CANCEL: pressed = null; sliding = scrolling = false; break;
        }
        invalidate();
        return true;
    }

    // ---- from outside ----
    void search(String t) { search = t.trim(); scroll = 0; invalidate(); }
    /** From the server: the player stays where he is in the menu. */
    void take(Model m) {
        long now = SystemClock.uptimeMillis();
        String held = pressed == null ? null : pressed.kind + pressed.id;
        model = m;
        pressed = null;
        if (page >= m.pages.size()) turn(0);
        for (Row r : m.rows) {
            Mine own = mine.get(r.id);
            if (own != null && own.until > now) r.v = own.v;
            if (r.page == page && held != null && held.equals(r.kind + r.id)) pressed = r;
        }
        if (said >= 0 && m.said != said && !m.say.isEmpty()) { toast = m.say; toastUntil = now + 3500; }
        said = m.said;
        invalidate();
    }
}
