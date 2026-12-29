package lightkeeper.android;

import android.content.Context;
import android.os.Environment;
import android.os.StatFs;
import java.io.*;
import java.util.*;
import java.util.zip.*;

/** Gets the player's own files ready: what they have copied into the folder Lightkeeper on the phone, and what comes with the app. */
final class Files {
    interface Progress { void at(String what, long done, long all); }
    static final class Problem extends Exception { Problem(String s) { super(s); } }
    static final String[] LIBS = { "libGame.so", "libNgSocialNet.so" };

    final Context context;
    final File home, base, game, state, srv;  // the app's own folder; the folder on the phone; the game's files folder; ours for the game; ours for the server
    Files(Context c) {
        context = c;
        home = c.getFilesDir();
        base = new File(Environment.getExternalStorageDirectory(), "Lightkeeper");
        game = new File(base, "files");
        state = new File(home, "state");
        srv = new File(home, "srv");
    }

    static void note(File f, String s) {
        try (FileWriter w = new FileWriter(f, true)) { w.write(s + "\n"); } catch (IOException e) { /* nobody to tell */ }
    }
    static String read(File f, int max) {
        try (RandomAccessFile r = new RandomAccessFile(f, "r")) {
            byte[] b = new byte[(int) Math.min(r.length(), max)];
            r.seek(r.length() - b.length);
            r.readFully(b);
            return new String(b, "UTF-8");
        } catch (IOException e) { return ""; }
    }
    static void copy(InputStream in, File to, long size, String what, long[] done, long all, Progress p) throws IOException {
        to.getParentFile().mkdirs();
        File part = new File(to.getPath() + ".part");
        try (OutputStream out = new FileOutputStream(part)) {
            byte[] b = new byte[1 << 20];
            long total = 0;
            for (int n; (n = in.read(b)) > 0; ) { out.write(b, 0, n); total += n; done[0] += n; if (p != null) p.at(what, done[0], all); }
            if (size >= 0 && total != size) throw new IOException(to.getName() + ": " + total + " of " + size + " bytes");
        }
        to.delete();
        if (!part.renameTo(to)) throw new IOException(to + " cannot be written");
    }
    private String mb(long n) { return n >= 1L << 30 ? String.format(Locale.US, "%.1f GB", n / 1e9) : Math.max(1, n / 1000000) + " MB"; }

    /** size and place of every file that belongs to the game, from list.txt in data.zip */
    private Map<String, Long> list(ZipFile z) throws IOException, Problem {
        ZipEntry e = z.getEntry("list.txt");
        if (e == null) throw new Problem("data.zip is not the one that MAKE PHONE FOLDER makes.");
        Map<String, Long> m = new LinkedHashMap<>();
        try (BufferedReader r = new BufferedReader(new InputStreamReader(z.getInputStream(e), "UTF-8"))) {
            for (String s; (s = r.readLine()) != null; ) { int i = s.indexOf(' '); if (i > 0) m.put(s.substring(i + 1), Long.parseLong(s.substring(0, i))); }
        }
        return m;
    }

    /** Everything up to the point where the game can start. */
    void prepare(Progress p) throws IOException, Problem {
        File zip = new File(base, "data.zip"), apk = new File(base, "base.apk");
        if (!base.isDirectory()) throw new Problem("There is no folder \"Lightkeeper\" on the phone yet. Copy it from the PC to the phone's internal storage, next to folders like Download.");
        if (!zip.exists()) throw new Problem("data.zip is missing in the folder Lightkeeper on the phone.");
        if (!apk.exists()) throw new Problem("base.apk is missing in the folder Lightkeeper on the phone.");
        ZipFile z;
        try { z = new ZipFile(zip); } catch (IOException e) { throw new Problem("data.zip is not complete. Copy it to the phone again."); }
        try {
            Map<String, Long> list = list(z);
            // The big packages lie in the folder itself and are moved to where the game expects them. All of them have to be complete before
            // the game sees any of it: it would throw its index away otherwise.
            List<String> missing = new ArrayList<>();
            for (Map.Entry<String, Long> e : list.entrySet()) {
                if (!e.getKey().endsWith(".mpk")) continue;
                File to = new File(base, e.getKey()), from = new File(base, to.getName());
                if (from.exists() && from.length() == e.getValue()) {
                    to.getParentFile().mkdirs();
                    if (to.exists()) to.delete();
                    if (!from.renameTo(to)) throw new Problem(from.getName() + " could not be moved to " + to.getParent());
                }
                if (!to.exists() || to.length() != e.getValue())
                    missing.add(to.getName() + (from.exists() ? " (" + mb(from.length()) + " of " + mb(e.getValue()) + " so far)" : " (" + mb(e.getValue()) + ")"));
            }
            Long want = list.get("base.apk");
            if (want != null && apk.length() != want) missing.add("base.apk (" + mb(apk.length()) + " of " + mb(want) + " so far)");
            if (!missing.isEmpty()) throw new Problem("Not all files are on the phone yet. Still to come:\n" + android.text.TextUtils.join("\n", missing));

            long all = 0;
            String mark = zip.length() + " " + zip.lastModified() + " " + apk.length() + " " + apk.lastModified();
            boolean known = mark.equals(read(new File(home, "ready.txt"), 200).trim());
            List<ZipEntry> todo = new ArrayList<>();
            for (Enumeration<? extends ZipEntry> it = z.entries(); it.hasMoreElements(); ) {
                ZipEntry e = it.nextElement();
                String n = e.getName();
                if (e.isDirectory() || n.equals("list.txt") || n.contains("..")) continue;
                File to = n.startsWith("runtime/") ? new File(srv, n) : new File(base, n);
                boolean index = n.startsWith("files/LocalData/Patch/") && (n.endsWith(".mpkinfo") || n.contains("patchlist") || n.contains("patchmd5"));
                boolean own = n.equals("runtime/gate_db.json") || n.equals("runtime/mod_menu.json");  // the save and the mods: the phone's own go on
                if (to.exists() && (own || (index || !known) && to.length() == e.getSize() || known && !index)) continue;
                todo.add(e);
                all += e.getSize();
            }
            List<String[]> parts = new ArrayList<>();  // what the game's own app holds: {name in base.apk, file}
            for (String l : LIBS) parts.add(new String[] { "lib/" + arch() + "/" + l, new File(home, "lib/" + l).getPath() });
            for (String a : new String[] { "Engine.mpk", "Engine.mpkinfo", "Resources.mpk", "Resources.mpkinfo" }) parts.add(new String[] { "assets/" + a, new File(state, "assets/" + a).getPath() });
            try (ZipFile a = new ZipFile(apk)) {
                List<String[]> need = new ArrayList<>();
                for (String[] q : parts) {
                    ZipEntry e = a.getEntry(q[0]);
                    if (e == null) throw new Problem("base.apk has no " + q[0] + ": it is not the game's app, or not for this phone.");
                    File to = new File(q[1]);
                    if (known && to.exists() && to.length() == e.getSize()) continue;
                    need.add(q);
                    all += e.getSize();
                }
                long free = new StatFs(home.getPath()).getAvailableBytes();
                if (free < all + (300L << 20)) throw new Problem("The phone needs " + mb(all + (300L << 20) - free) + " more free space.");
                long[] done = { 0 };
                for (ZipEntry e : todo) {
                    String n = e.getName();
                    try (InputStream in = z.getInputStream(e)) { copy(in, n.startsWith("runtime/") ? new File(srv, n) : new File(base, n), e.getSize(), "Unpacking the game's data", done, all, p); }
                }
                for (String[] q : need) {
                    ZipEntry e = a.getEntry(q[0]);
                    try (InputStream in = a.getInputStream(e)) { copy(in, new File(q[1]), e.getSize(), "Unpacking the game's app", done, all, p); }
                }
            } catch (ZipException e) { throw new Problem("base.apk is not complete. Copy it to the phone again."); }
            for (Map.Entry<String, Long> e : list.entrySet())  // folders that the game wants to find
                if (e.getKey().endsWith("/")) new File(base, e.getKey()).mkdirs();
            own(p);
            try (FileWriter w = new FileWriter(new File(home, "ready.txt"))) { w.write(mark); }
        } finally { z.close(); }
    }
    static String arch() { return android.os.Build.SUPPORTED_ABIS[0].startsWith("x86") ? "x86_64" : "arm64-v8a"; }

    /** The server and its Python, from this app. */
    private void own(Progress p) throws IOException {
        String now;
        try { now = "" + context.getPackageManager().getPackageInfo(context.getPackageName(), 0).lastUpdateTime; } catch (Exception e) { now = "?"; }
        File mark = new File(home, "app.txt");
        if (now.equals(read(mark, 100).trim())) return;
        long[] done = { 0 };
        try (InputStream in = context.getAssets().open("python.zip")) { copy(in, new File(home, "python.zip"), -1, "Unpacking the server", done, 0, p); }
        delete(new File(srv, "server"));
        try (ZipInputStream z = new ZipInputStream(context.getAssets().open("server.zip"))) {
            for (ZipEntry e; (e = z.getNextEntry()) != null; ) if (!e.isDirectory()) copy(z, new File(srv, e.getName()), -1, "Unpacking the server", done, 0, p);
        }
        new File(srv, "runtime").mkdirs();
        try (FileWriter w = new FileWriter(mark)) { w.write(now); }
    }
    static void delete(File f) {
        File[] in = f.listFiles();
        if (in != null) for (File x : in) delete(x);
        f.delete();
    }

    /** The game's own launcher stops if it takes the phone for an emulator. Its log says so, and the next start answers that question for it. True: that has just happened. */
    boolean learn() {
        File note = new File(state, "taken_for_emulator");
        File[] l = new File(game, "LocalData/Log").listFiles();
        if (l == null || note.exists()) return false;
        File last = null;
        for (File f : l) if (f.getName().startsWith("LauncherLog") && (last == null || f.lastModified() > last.lastModified())) last = f;
        if (last == null || !new File(state, "game.log").exists() || last.lastModified() < new File(context.getApplicationInfo().sourceDir).lastModified()) return false;
        String s = read(last, 4000).trim();
        if (!s.endsWith("------->missing-x86so-on-emulator")) return false;
        note(note, "1");
        return true;
    }

    /** All that helps to find out what went wrong, in one file. */
    File logs() throws IOException {
        File out = new File(context.getCacheDir(), "lightkeeper-log.zip");
        try (ZipOutputStream z = new ZipOutputStream(new FileOutputStream(out))) {
            add(z, "phone.txt", phone().getBytes("UTF-8"));
            for (String n : new String[] { "game.log", "game.before.log", "overlay.txt" }) add(z, n, read(new File(state, n), 6 << 20).getBytes("UTF-8"));
            for (String n : new String[] { "mod_menu.json", "graphics.json" }) add(z, n, read(new File(srv, "runtime/" + n), 1 << 16).getBytes("UTF-8"));
            for (String n : new String[] { "lightkeeper_mods.log", "lightkeeper_graphics.log", "lightkeeper_graphics.json" }) add(z, n, read(new File(Environment.getExternalStorageDirectory(), n), 1 << 18).getBytes("UTF-8"));
            add(z, "server.txt", read(new File(srv, "runtime/server.out.txt"), 2 << 20).getBytes("UTF-8"));
            File[] l = new File(game, "LocalData/Log").listFiles();
            if (l != null) {
                Arrays.sort(l, new Comparator<File>() { @Override public int compare(File a, File b) { return Long.compare(b.lastModified(), a.lastModified()); } });
                for (int i = 0; i < l.length && i < 3; i++) add(z, "launcher-" + i + ".txt", read(l[i], 1 << 20).getBytes("UTF-8"));
            }
            exits(z);
        }
        return out;
    }
    private static void add(ZipOutputStream z, String name, byte[] b) throws IOException { z.putNextEntry(new ZipEntry(name)); z.write(b); z.closeEntry(); }
    private String phone() {
        StringBuilder s = new StringBuilder();
        s.append(android.os.Build.MANUFACTURER).append(' ').append(android.os.Build.MODEL).append(", Android ").append(android.os.Build.VERSION.RELEASE).append(" (").append(android.os.Build.VERSION.SDK_INT)
         .append("), ").append(android.os.Build.DISPLAY).append(", ").append(Arrays.toString(android.os.Build.SUPPORTED_ABIS)).append("\nfree: ").append(mb(new StatFs(home.getPath()).getAvailableBytes())).append('\n');
        for (File d : new File[] { base, new File(game, "LocalData/Patch"), new File(home, "lib"), new File(state, "assets"), new File(srv, "runtime") }) {
            s.append(d).append('\n');
            File[] in = d.listFiles();
            if (in != null) for (File f : in) s.append("  ").append(f.length()).append(' ').append(f.getName()).append(f.isDirectory() ? "/" : "").append('\n');
        }
        return s.toString();
    }
    /** What Android itself knows about why the game or the server has ended (Android 11 and later). */
    private void exits(ZipOutputStream z) throws IOException {
        try {
            Object am = context.getSystemService(Context.ACTIVITY_SERVICE);
            List<?> l = (List<?>) am.getClass().getMethod("getHistoricalProcessExitReasons", String.class, int.class, int.class).invoke(am, null, 0, 8);
            StringBuilder s = new StringBuilder();
            int k = 0;
            for (Object o : l) {
                s.append(o).append('\n');
                InputStream in = (InputStream) o.getClass().getMethod("getTraceInputStream").invoke(o);
                if (in == null || k > 2) continue;
                ByteArrayOutputStream b = new ByteArrayOutputStream();
                byte[] c = new byte[65536];
                for (int n; (n = in.read(c)) > 0 && b.size() < 4 << 20; ) b.write(c, 0, n);
                in.close();
                add(z, "trace-" + k++ + ".bin", b.toByteArray());
            }
            add(z, "exits.txt", s.toString().getBytes("UTF-8"));
        } catch (ReflectiveOperationException | RuntimeException e) { /* an older Android */ }
    }
}
