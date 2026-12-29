package lightkeeper.android;

import android.content.*;
import android.database.*;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import java.io.*;

/** Hands the log file to the app that the player shares it with. Nothing else can be read through it. */
public final class Logs extends ContentProvider {
    static final Uri URI = Uri.parse("content://lightkeeper.android.logs/lightkeeper-log.zip");
    private File file() { return new File(getContext().getCacheDir(), "lightkeeper-log.zip"); }
    @Override public boolean onCreate() { return true; }
    @Override public String getType(Uri u) { return "application/zip"; }
    @Override public ParcelFileDescriptor openFile(Uri u, String mode) throws FileNotFoundException {
        if (!URI.equals(u)) throw new FileNotFoundException();
        return ParcelFileDescriptor.open(file(), ParcelFileDescriptor.MODE_READ_ONLY);
    }
    @Override public Cursor query(Uri u, String[] c, String s, String[] a, String o) {
        MatrixCursor m = new MatrixCursor(new String[] { "_display_name", "_size" });
        m.addRow(new Object[] { file().getName(), file().length() });
        return m;
    }
    @Override public Uri insert(Uri u, ContentValues v) { return null; }
    @Override public int delete(Uri u, String s, String[] a) { return 0; }
    @Override public int update(Uri u, ContentValues v, String s, String[] a) { return 0; }
}
