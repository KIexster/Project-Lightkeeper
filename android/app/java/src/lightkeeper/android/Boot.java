package lightkeeper.android;

/** The game's side of the native library (app/native/activity.c). Only the process of the game loads it. */
final class Boot {
    static native void setup(String[] texts, int[] numbers, float hz);
    static native void text(String text, boolean done);
    static native void battery(int percent, boolean charging);
    /** How many pictures the game has shown so far. */
    static native int frames();
}
