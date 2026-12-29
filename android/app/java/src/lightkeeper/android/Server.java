package lightkeeper.android;

import android.app.Service;
import android.content.Intent;
import android.os.Binder;
import android.os.IBinder;
import java.io.File;

/** The offline server (Project Lightkeeper's own, in Python), in a process of its own. It runs as long as somebody is bound to it. */
public final class Server extends Service {
    static final int PORT = 47000;
    static native int serve(String lib, String dir, int port);

    @Override public IBinder onBind(Intent i) { return new Binder(); }
    @Override public void onCreate() {
        super.onCreate();
        final File home = getFilesDir();
        new Thread(null, new Runnable() {
            @Override public void run() {
                int r;
                try {
                    System.loadLibrary("lkserver");
                    r = serve(new File(home, "python.zip").getPath(), new File(home, "srv").getPath(), PORT);
                } catch (Throwable t) { r = -1; Files.note(new File(home, "srv/runtime/server.out.txt"), t.toString()); }
                Files.note(new File(home, "srv/runtime/server.out.txt"), "the server has ended (" + r + ")");
                System.exit(1);
            }
        }, "server", 64 << 20).start();
    }
    @Override public void onDestroy() { super.onDestroy(); System.exit(0); }
}
