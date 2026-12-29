package lightkeeper.android;

import android.content.Context;
import android.view.HapticFeedbackConstants;
import java.io.*;
import java.util.Locale;
import org.json.*;

/**
 * The pages Mods and Settings of the app. What is on them is in settings.json, which the server reads as well (app/server/pages.py). What the player
 * chooses goes into one file for each page, at once. The server looks at both when he comes into the game, and writes them itself when he changes
 * something in the menu there. So there is nothing to save, and nothing here needs the game's files to be ready.
 */
final class Pages implements MenuView.Player {
    static final String MODS = "mods", GRAPHICS = "graphics";
    final MenuView view;
    private final String name;
    private final File file;
    private final JSONArray rows;
    private JSONObject now = new JSONObject();

    Pages(Context c, Files files, String page) {
        name = page;
        file = file(files, page);
        rows = rows(c, page);
        view = new MenuView(c, c.getResources().getDisplayMetrics().density, this, true);
        view.setBackgroundColor(Start.BACK);
        show();
    }
    private static File file(Files files, String page) { return new File(files.srv, page.equals(MODS) ? "runtime/mod_menu.json" : "runtime/graphics.json"); }
    private static JSONArray rows(Context c, String page) {
        try (InputStream in = c.getAssets().open("settings.json")) {
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            byte[] part = new byte[16384];
            for (int n; (n = in.read(part)) > 0; ) b.write(part, 0, n);
            return new JSONObject(b.toString("UTF-8")).getJSONArray(page);
        } catch (IOException | JSONException e) { return new JSONArray(); }
    }

    /** What the player has chosen now; the server may have changed it since. */
    void show() {
        try { now = new JSONObject(Files.read(file, 1 << 20)); } catch (JSONException e) { now = new JSONObject(); }  // nothing chosen yet
        if (name.equals(MODS) && !now.has("star")) now.remove("whole");  // the file came from the PC, where the whole map is on from the start
        StringBuilder s = new StringBuilder("page|").append(name).append('\n');
        for (int i = 0; i < rows.length(); i++) {
            JSONObject r = rows.optJSONObject(i);
            String kind = r.optString("kind"), id = r.optString("id"), label = r.optString("label"), hint = r.optString("hint");
            s.append(kind).append('|');
            if (!id.isEmpty()) s.append(id).append('|');
            s.append(label);
            if (kind.equals("choice")) {
                JSONArray names = r.optJSONArray("names");
                s.append('|').append(now.optInt(id)).append('|');
                for (int k = 0; k < names.length(); k++) s.append(k > 0 ? ";" : "").append(names.optString(k));
            } else if (kind.equals("toggle")) s.append('|').append(now.optInt(id, r.optInt("start")));
            else if (kind.equals("slider"))
                s.append(String.format(Locale.US, "|%.3f|%.3f|%.3f|%.3f|", now.optDouble(id, r.optDouble("start")), r.optDouble("from"), r.optDouble("to"), r.optDouble("step"))).append(r.optString("unit"));
            if (kind.equals("choice") || kind.equals("toggle") || kind.equals("button")) s.append('|').append(hint);
            s.append('\n');
        }
        view.take(MenuView.parse(s.toString()));
    }

    // ---- the player ----
    @Override public void tell(String id, String v) {
        try {
            boolean all = v.equals("press");  // the only button of each page: everything as it was
            for (int i = 0; i < rows.length(); i++) {
                JSONObject r = rows.getJSONObject(i);
                String kind = r.optString("kind"), it = r.optString("id");
                if (it.isEmpty() || kind.equals("button") || !all && !it.equals(id)) continue;
                double to = all ? r.optDouble("start", 0) : Double.parseDouble(v);
                if (kind.equals("slider")) now.put(it, to); else now.put(it, (int) Math.round(to));
            }
            if (name.equals(MODS) && !now.has("star")) now.put("star", 1);
            write();
            view.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
            if (all) show();
        } catch (JSONException | IOException e) { android.widget.Toast.makeText(view.getContext(), "This could not be saved: " + e.getMessage(), android.widget.Toast.LENGTH_LONG).show(); }
    }
    private void write() throws IOException, JSONException {
        file.getParentFile().mkdirs();
        File part = new File(file.getPath() + ".app");
        try (Writer w = new OutputStreamWriter(new FileOutputStream(part), "UTF-8")) { w.write(now.toString(1)); }
        if (!part.renameTo(file)) throw new IOException(file.getName());
    }
    @Override public void close() { }
    @Override public void search(String now) { }
}
