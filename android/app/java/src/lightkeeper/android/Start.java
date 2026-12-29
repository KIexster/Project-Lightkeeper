package lightkeeper.android;

import android.app.Activity;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.net.Uri;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.net.*;

/** The first screen. Play gets the files ready, starts the server and then the game; Mods and Settings are what is on in it (Pages.java). */
public final class Start extends Activity {
    static final int BACK = 0xFF0B1220;
    private static final int CARD = 0xFF141E30, TEXT = 0xFFE8EEF7, SOFT = 0xFF9FB0C8, GOLD = 0xFFE9C46A;
    private TextView title, text;
    private ProgressBar bar;
    private Button main, log;
    private Files files;
    private View[] pages;
    private Pages mods, graphics;
    private TabsView tabs;
    private boolean busy, bound, ready;
    private String again;
    private final ServiceConnection server = new ServiceConnection() {
        @Override public void onServiceConnected(ComponentName n, IBinder b) { }
        @Override public void onServiceDisconnected(ComponentName n) { }
    };

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        files = new Files(this);
        getWindow().setStatusBarColor(BACK);
        getWindow().setNavigationBarColor(BACK);
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.VERTICAL);
        l.setGravity(Gravity.CENTER);
        l.setPadding(dp(24), dp(24), dp(24), dp(24));
        l.setBackgroundColor(BACK);
        ImageView i = new ImageView(this);
        i.setImageResource(getResources().getIdentifier("tile", "drawable", getPackageName()));
        l.addView(i, new LinearLayout.LayoutParams(dp(176), dp(176)));
        title = say(l, 22, TEXT, true);
        text = say(l, 15, SOFT, false);
        bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(1000);
        bar.setProgressTintList(android.content.res.ColorStateList.valueOf(GOLD));
        l.addView(bar, with(dp(16), wide()));
        main = button(l, GOLD, BACK);
        main.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { next(); } });
        log = button(l, CARD, TEXT);
        log.setText("Send the log");
        log.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { share(); } });
        ScrollView s = new ScrollView(this);
        s.setFillViewport(true);
        s.setBackgroundColor(BACK);
        s.addView(l);
        mods = new Pages(this, files, Pages.MODS);
        graphics = new Pages(this, files, Pages.GRAPHICS);
        pages = new View[] { s, mods.view, graphics.view };
        FrameLayout f = new FrameLayout(this);
        int most = getResources().getDisplayMetrics().widthPixels > dp(600) ? dp(560) : ViewGroup.LayoutParams.MATCH_PARENT;  // a wide screen: not from edge to edge
        for (View v : pages) f.addView(v, new FrameLayout.LayoutParams(v == s ? ViewGroup.LayoutParams.MATCH_PARENT : most, ViewGroup.LayoutParams.MATCH_PARENT, Gravity.CENTER_HORIZONTAL));
        tabs = new TabsView(this, getResources().getDisplayMetrics().density, new TabsView.Turner() { @Override public void turn(int to) { open(to); } });
        LinearLayout all = new LinearLayout(this);
        all.setOrientation(LinearLayout.VERTICAL);
        all.setBackgroundColor(BACK);
        all.setFitsSystemWindows(true);
        all.addView(f, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        all.addView(tabs, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(TabsView.HEIGHT)));
        setContentView(all);
        open(0);
    }
    private void open(int page) {
        for (int i = 0; i < pages.length; i++) pages[i].setVisibility(i == page ? View.VISIBLE : View.GONE);
        tabs.set(page);
        if (page == 1) mods.show(); else if (page == 2) graphics.show();
    }
    @Override public void onBackPressed() { if (tabs.page() > 0) open(0); else super.onBackPressed(); }
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private int wide() { return Math.min(dp(420), getResources().getDisplayMetrics().widthPixels - dp(48)); }
    private LinearLayout.LayoutParams with(int top, int width) { LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(width, ViewGroup.LayoutParams.WRAP_CONTENT); p.topMargin = top; return p; }
    private TextView say(LinearLayout l, int size, int colour, boolean bold) {
        TextView t = new TextView(this);
        t.setTextSize(size);
        t.setTextColor(colour);
        t.setGravity(Gravity.CENTER);
        t.setLineSpacing(0, 1.15f);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        l.addView(t, with(dp(bold ? 16 : 8), wide()));
        return t;
    }
    private Button button(LinearLayout l, int back, int front) {
        Button b = new Button(this);
        GradientDrawable g = new GradientDrawable();
        g.setColor(back);
        g.setCornerRadius(dp(14));
        b.setBackground(new RippleDrawable(android.content.res.ColorStateList.valueOf(0x33FFFFFF), g, null));
        b.setTextColor(front);
        b.setAllCaps(false);
        b.setTextSize(16);
        b.setMinHeight(dp(52));
        l.addView(b, with(dp(16), wide()));
        return b;
    }
    private void show(String t, String s, String button, int progress) {
        title.setText(t);
        text.setText(s);
        main.setVisibility(button == null ? View.GONE : View.VISIBLE);
        if (button != null) main.setText(button);
        bar.setVisibility(progress == -2 ? View.GONE : View.VISIBLE);
        bar.setIndeterminate(progress == -1);
        if (progress >= 0) bar.setProgress(progress);
        log.setVisibility(busy ? View.GONE : View.VISIBLE);
    }

    private boolean allowed() {
        try { return (Boolean) Environment.class.getMethod("isExternalStorageManager").invoke(null); } catch (ReflectiveOperationException e) { return true; }
    }
    @Override protected void onResume() {
        super.onResume();
        open(tabs.page());  // back from the game: something may have been changed there
        if (busy) return;
        if (files.learn()) again = "The game took this phone for an emulator and stopped. Lightkeeper has made a note of it: press Play once more.";
        if (!allowed()) { show("Lightkeeper", "The game's files are in the folder Lightkeeper on this phone. To read them, the app needs \"All files access\".", "Allow access", -2); return; }
        prepare();
    }
    private void next() {
        if (!allowed()) {
            try { startActivity(new Intent("android.settings.MANAGE_APP_ALL_FILES_ACCESS_PERMISSION", Uri.parse("package:" + getPackageName()))); }
            catch (ActivityNotFoundException e) { startActivity(new Intent("android.settings.MANAGE_ALL_FILES_ACCESS_PERMISSION")); }
            return;
        }
        if (ready) play(); else prepare();
    }

    private void prepare() {
        if (busy) return;
        busy = true;
        ready = false;
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        show("Checking the files", "One moment", null, -1);
        new Thread() { @Override public void run() {
            String problem = null;
            final long[] last = { 0 };
            try {
                files.prepare(new Files.Progress() { @Override public void at(final String what, final long done, final long all) {
                    if (System.currentTimeMillis() - last[0] < 100) return;
                    last[0] = System.currentTimeMillis();
                    runOnUiThread(new Runnable() { @Override public void run() { show("Getting ready", what + ". This happens once.", null, all > 0 ? (int) (done * 1000 / all) : -1); } });
                } });
            } catch (Files.Problem e) { problem = e.getMessage(); }
            catch (Exception e) { problem = "Something went wrong while the files were being prepared:\n" + e; }
            done(problem, "Ready to play", "The first start takes longer: the server makes its keys, and the game its shaders.");
        } }.start();
    }
    private void done(final String problem, final String t, final String s) {
        runOnUiThread(new Runnable() { @Override public void run() {
            busy = false;
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            ready = problem == null;
            show(ready ? t : "Not ready yet", !ready ? problem : again != null ? again : s, ready ? "Play" : "Check again", -2);
        } });
    }

    private static boolean answers() {
        try (Socket s = new Socket()) { s.connect(new InetSocketAddress("127.0.0.1", Server.PORT), 300); return true; } catch (IOException e) { return false; }
    }
    private void play() {
        if (busy) return;
        busy = true;
        show("Starting the server", "It runs on this phone only. Nothing goes to the internet.", null, -1);
        final File out = new File(files.srv, "runtime/server.out.txt");
        if (!bound) { out.delete(); bound = bindService(new Intent(this, Server.class), server, BIND_AUTO_CREATE | BIND_IMPORTANT); }
        new Thread() { @Override public void run() {
            String problem = "The server did not start within two minutes. Please send the log.";
            for (int i = 0; i < 240; i++) {
                if (answers()) { problem = null; break; }
                if (Files.read(out, 4000).contains("the server has ended")) { problem = "The server could not start. Please send the log."; break; }
                SystemClock.sleep(500);
            }
            if (problem == null) try {
                File ca = new File(files.srv, "runtime/server_pki/ca.crt");
                try (InputStream in = new FileInputStream(ca)) { Files.copy(in, new File(files.state, "server_pki/ca.crt"), -1, "", new long[1], 0, null); }
            } catch (IOException e) { problem = "The server's certificate is not there: " + e; }
            final String p = problem;
            runOnUiThread(new Runnable() { @Override public void run() {
                if (p == null) { startActivity(new Intent(Start.this, Game.class)); busy = false; }
                else { unbind(); done(p, "", ""); }
            } });
        } }.start();
    }
    private void unbind() { if (bound) { unbindService(server); bound = false; } }
    @Override protected void onDestroy() { unbind(); super.onDestroy(); }

    private void share() {
        try { files.logs(); } catch (IOException e) { Toast.makeText(this, "The log could not be written: " + e, Toast.LENGTH_LONG).show(); return; }
        Intent i = new Intent(Intent.ACTION_SEND).setType("application/zip").putExtra(Intent.EXTRA_STREAM, Logs.URI).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        i.setClipData(ClipData.newRawUri("log", Logs.URI));
        startActivity(Intent.createChooser(i, "Send the log"));
    }
}
