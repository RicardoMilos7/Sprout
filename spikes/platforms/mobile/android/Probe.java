package org.sprout.spike;

import android.app.Activity;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioTrack;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Zero network/storage permissions. No Canvas/GLES fake for a missing GPU surface.
    Every line it logs is something that happened: drive.py reads them. */
public final class Probe extends Activity implements SurfaceHolder.Callback, View.OnTouchListener {
    static { System.loadLibrary("sproutprobe"); }
    private native int open(Surface s, int w, int h);
    private native int draw(boolean pressed);
    private native void close();
    private native byte[] clip();
    private AudioTrack sound;
    private TextView status;
    private SurfaceView surface;
    private boolean ready, resumed;
    private int pointer = -1;
    private final Handler later = new Handler(Looper.getMainLooper());
    private static void report(String line) { Log.i("SproutProbe", line); }

    private void paint(boolean pressed) {
        int code = draw(pressed);
        report("draw pressed=" + (pressed ? 1 : 0) + " status=" + code);
        if (code < 0) status.setText("Native GPU draw failed (" + code + ")");
    }
    // The device's own count of frames it has played, not the call that asked for them.
    private void watchCue(final AudioTrack track, final int tries) {
        if (track != sound) return;
        int played = track.getPlaybackHeadPosition();
        if (played >= CUE) report("cue played frames=" + played);
        else if (tries == 0) report("FAIL cue stopped at " + played);
        else later.postDelayed(new Runnable() {
            @Override public void run() { watchCue(track, tries - 1); }
        }, 50);
    }
    private static final int CUE = 960;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        status = new TextView(this);
        status.setGravity(Gravity.CENTER);
        status.setText("Waiting for native window");
        surface = new SurfaceView(this);
        surface.setContentDescription("Press for Sprout triangle color and sound");
        root.addView(status);
        root.addView(surface, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(root);
        surface.getHolder().addCallback(this);
        surface.setOnTouchListener(this);
    }
    @Override public boolean onTouch(View view, MotionEvent e) {
        int action = e.getActionMasked();
        if (action == MotionEvent.ACTION_DOWN && pointer == -1) {
            pointer = e.getPointerId(0);
            report("touch down");
            if (ready) paint(true);
            if (sound != null) {
                if (sound.getPlayState() == AudioTrack.PLAYSTATE_PLAYING) sound.stop();
                if (sound.reloadStaticData() != AudioTrack.SUCCESS) status.setText("PCM reload failed");
                else { sound.play(); watchCue(sound, 100); }
            }
        } else if (action == MotionEvent.ACTION_CANCEL ||
                ((action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_POINTER_UP)
                && pointer == e.getPointerId(e.getActionIndex()))) {
            pointer = -1;
            report(action == MotionEvent.ACTION_CANCEL ? "touch cancelled" : "touch up");
            if (ready) paint(false);
        }
        return true;
    }

    // AudioTrack is the sink only; Carrot generates all PCM.
    private void loadSound() {
        byte[] w = clip();
        if (w == null || w.length != 44 + CUE * 2) throw new IllegalStateException("Invalid Carrot PCM fixture");
        AudioTrack track = new AudioTrack.Builder().setAudioAttributes(new AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_GAME).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build())
            .setAudioFormat(new AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_16BIT)
            .setSampleRate(16000).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build())
            .setBufferSizeInBytes(w.length - 44).setTransferMode(AudioTrack.MODE_STATIC).build();
        if (track.write(w, 44, w.length - 44) != w.length - 44) { track.release(); throw new IllegalStateException("Short PCM upload"); }
        sound = track;
    }
    private void reopen(int w, int h) {
        ready = false;
        pointer = -1;
        if (!resumed || !surface.getHolder().getSurface().isValid() || w <= 0 || h <= 0) return;
        int code = open(surface.getHolder().getSurface(), w, h);
        ready = code == 1;
        report("open " + w + "x" + h + " status=" + code);
        status.setText(ready ? "Touch for orange + click" :
            "Native GPU not presented (" + code + "). Touch to test PCM.");
        if (ready) paint(false);
    }
    @Override public void surfaceCreated(SurfaceHolder h) {}
    @Override public void surfaceChanged(SurfaceHolder h, int format, int w, int height) { reopen(w, height); }
    @Override public void surfaceDestroyed(SurfaceHolder h) { ready = false; pointer = -1; close(); }
    @Override public void onResume() { super.onResume(); resumed = true; loadSound(); reopen(surface.getWidth(), surface.getHeight()); }
    @Override public void onPause() {
        resumed = ready = false; pointer = -1; close();
        report("paused, surface closed");
        if (sound != null) { sound.release(); sound = null; }
        super.onPause();
    }
}
