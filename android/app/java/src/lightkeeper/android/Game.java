package lightkeeper.android;

import android.app.*;
import android.content.*;
import android.os.*;
import android.text.*;
import android.util.DisplayMetrics;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.io.File;
import java.lang.reflect.Method;

/** The game itself: Android's NativeActivity with liblightkeeper.so, which loads the player's own libGame.so. In a process of its own. */
public final class Game extends NativeActivity {
    private final ServiceConnection server = new ServiceConnection() {
        @Override public void onServiceConnected(ComponentName n, IBinder b) { }
        @Override public void onServiceDisconnected(ComponentName n) { tell("The offline server has stopped. Start the game again."); }
    };
    private final BroadcastReceiver battery = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent i) {
            int all = i.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
            Boot.battery(all > 0 ? i.getIntExtra(BatteryManager.EXTRA_LEVEL, 100) * 100 / all : 100, i.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) != 0);
        }
    };
    /** What is typed into a text field, letter by letter, and at the end. */
    private interface Typed { void text(String t, boolean done); }
    private static final Typed TO_GAME = new Typed() { @Override public void text(String t, boolean done) { Boot.text(t, done); } };
    private Dialog field;
    private long back;
    private Overlay overlay;
    private boolean searching;  // in the mod menu: the keyboard has the focus, and the game does not have to know

    @Override protected void onCreate(Bundle saved) {
        Files f = new Files(this);
        Display d = getWindowManager().getDefaultDisplay();
        DisplayMetrics m = new DisplayMetrics();
        d.getRealMetrics(m);
        ActivityManager.MemoryInfo mem = new ActivityManager.MemoryInfo();
        ((ActivityManager) getSystemService(ACTIVITY_SERVICE)).getMemoryInfo(mem);
        new File(f.state, "game.log").renameTo(new File(f.state, "game.before.log"));
        System.loadLibrary("lightkeeper");
        Boot.setup(new String[] { f.game.getPath(), new File(f.base, "base.apk").getPath(), new File(f.home, "lib").getPath(), f.state.getPath(),
                                  Build.MODEL, Build.BRAND, Build.VERSION.RELEASE, Build.MANUFACTURER, Build.DEVICE, Build.PRODUCT, Build.HARDWARE, Build.BOARD, Build.FINGERPRINT, Build.VERSION.INCREMENTAL },
                   new int[] { Math.max(m.widthPixels, m.heightPixels), Math.min(m.widthPixels, m.heightPixels), Build.VERSION.SDK_INT, (int) (mem.totalMem >> 20), Server.PORT,
                               getIntent().getIntExtra("log", 2) }, d.getRefreshRate());
        Window w = getWindow();
        w.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON | WindowManager.LayoutParams.FLAG_FULLSCREEN);
        WindowManager.LayoutParams a = w.getAttributes();
        try { a.getClass().getField("layoutInDisplayCutoutMode").setInt(a, Build.VERSION.SDK_INT >= 30 ? 3 : 1); w.setAttributes(a); } catch (ReflectiveOperationException e) { /* before Android 9 */ }
        bindService(new Intent(this, Server.class), server, BIND_AUTO_CREATE | BIND_IMPORTANT);
        setVolumeControlStream(android.media.AudioManager.STREAM_MUSIC);
        super.onCreate(saved);  // loads the game
        registerReceiver(battery, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        full();
        fast(d);
        overlay = new Overlay(this, new Overlay.Asker() { @Override public void ask(String now) {
            searching = true;
            edit(now, 38, new Typed() { @Override public void text(String t, boolean done) { overlay.searched(t); if (done) searching = false; } });
        }
        @Override public void note(String what) { Files.note(new File(getFilesDir(), "state/overlay.txt"), what); } });
    }
    private boolean resumed;
    @Override protected void onResume() { super.onResume(); resumed = true; if (hasWindowFocus()) overlay.run(true); }
    @Override protected void onPause() { resumed = false; overlay.run(false); super.onPause(); }
    private void fast(Display d) {  // the highest rate that the screen has at its present size
        Display.Mode now = d.getMode(), best = now;
        for (Display.Mode x : d.getSupportedModes())
            if (x.getPhysicalWidth() == now.getPhysicalWidth() && x.getPhysicalHeight() == now.getPhysicalHeight() && x.getRefreshRate() > best.getRefreshRate()) best = x;
        WindowManager.LayoutParams a = getWindow().getAttributes();
        a.preferredDisplayModeId = best.getModeId();
        getWindow().setAttributes(a);
    }
    private void full() {
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION |
            View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }
    @Override public void onWindowFocusChanged(boolean on) {
        if (on || !searching) super.onWindowFocusChanged(on);
        if (!on) return;
        full();
        if (resumed) overlay.run(true);
    }
    @Override public void onBackPressed() {
        if (System.currentTimeMillis() - back < 2500) { finish(); return; }
        back = System.currentTimeMillis();
        Toast.makeText(this, "Go back once more to leave the game", Toast.LENGTH_SHORT).show();
    }
    @Override protected void onDestroy() {
        overlay.run(false);
        try { unregisterReceiver(battery); unbindService(server); } catch (RuntimeException e) { /* was not there */ }
        super.onDestroy();  // ends this process
    }

    /** Called by the library, on any thread: something the player has to know. */
    void tell(final String text) {
        runOnUiThread(new Runnable() { @Override public void run() {
            if (isFinishing()) return;
            new AlertDialog.Builder(Game.this).setTitle("Lightkeeper").setMessage(text).setCancelable(false).setPositiveButton("Close", new DialogInterface.OnClickListener() {
                @Override public void onClick(DialogInterface d, int i) { finish(); } }).show();
        } });
    }
    /** Called by the library, on any thread: the game opens or closes one of its text fields. */
    void textField(final boolean open, final String text, final int limit) {
        runOnUiThread(new Runnable() { @Override public void run() {
            if (field != null) { Dialog f = field; field = null; searching = false; f.dismiss(); }
            if (open && !isFinishing()) edit(text, limit, TO_GAME);
        } });
    }
    private void edit(String text, int limit, final Typed to) {
        final EditText e = new EditText(this);
        e.setText(text);
        e.setSelection(e.getText().length());
        e.setSingleLine(true);
        e.setImeOptions(EditorInfo.IME_ACTION_DONE | EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_FULLSCREEN);
        if (limit > 0) e.setFilters(new InputFilter[] { new InputFilter.LengthFilter(limit) });
        final Dialog d = new Dialog(this, android.R.style.Theme_DeviceDefault_Dialog_NoActionBar);
        d.setContentView(e, new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        Window w = d.getWindow();
        w.setLayout(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        w.setGravity(Gravity.BOTTOM);
        w.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_VISIBLE | WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        e.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a, int b, int c) { }
            @Override public void onTextChanged(CharSequence s, int a, int b, int c) { }
            @Override public void afterTextChanged(Editable s) { if (field == d) to.text(s.toString(), false); }
        });
        e.setOnEditorActionListener(new TextView.OnEditorActionListener() { @Override public boolean onEditorAction(TextView v, int a, KeyEvent k) { d.dismiss(); return true; } });
        d.setOnDismissListener(new DialogInterface.OnDismissListener() { @Override public void onDismiss(DialogInterface i) {
            if (field != d) return;  // closed by the game
            field = null;
            to.text(e.getText().toString(), true);
            full();
        } });
        field = d;
        d.show();
        e.requestFocus();
    }
}
