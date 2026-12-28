package org.sprout.engine;

import android.app.Activity;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.SparseBooleanArray;
import android.view.DisplayCutout;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowInsets;
import android.widget.TextView;

/** OS host only: the native game owns all input interpretation and pixels. */
public final class GameScreen extends Activity {
    private static native long nOpen();
    private static native int nWidth();
    private static native int nHeight();
    private static native void nActive(long game,boolean active);
    private static native void nTouch(long game,int action,int id,int x,int y);
    private static native boolean nFrame(long game,int elapsedMicros,int[] pixels);
    private static native void nClose(long game);
    private Surface gameView;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        try {
            System.loadLibrary("sproutgame"); gameView=new Surface(this); setContentView(gameView);
        } catch (RuntimeException | LinkageError e) {
            TextView problem=new TextView(this);
            problem.setText("This game could not start: "+e.getMessage());setContentView(problem);
        }
    }
    @Override public void onResume(){super.onResume();if(gameView!=null)gameView.active(true);}
    @Override public void onPause(){if(gameView!=null)gameView.active(false);super.onPause();}
    @Override public void onDestroy(){if(gameView!=null)gameView.close();super.onDestroy();}
    private static final class Surface extends View {
        final int width,height;
        final int[] pixels;
        final Bitmap image;
        final Paint nearest=new Paint();
        final RectF court=new RectF();
        final SparseBooleanArray contacts=new SparseBooleanArray(8);
        long owner,previous;
        boolean running;
        Surface(Context context){
            super(context);width=nWidth();height=nHeight();
            if(width<1||height<1||width>2048||height>2048)throw new IllegalStateException("Unsupported native surface dimensions");
            pixels=new int[width*height];image=Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888);
            owner=nOpen();if(owner==0)throw new IllegalStateException("Game ABI or initialization failed");
            nearest.setFilterBitmap(false);setFocusable(true);setContentDescription("Sprout game surface");
        }
        void active(boolean yes){if(owner!=0)nActive(owner,yes);contacts.clear();previous=0;running=yes;if(yes)invalidate();}
        void close(){active(false);if(owner!=0){nClose(owner);owner=0;}}
        @Override public WindowInsets onApplyWindowInsets(WindowInsets insets) {
            DisplayCutout cut=insets.getDisplayCutout();
            setPadding(Math.max(insets.getSystemWindowInsetLeft(),cut==null?0:cut.getSafeInsetLeft()),
                Math.max(insets.getSystemWindowInsetTop(),cut==null?0:cut.getSafeInsetTop()),
                Math.max(insets.getSystemWindowInsetRight(),cut==null?0:cut.getSafeInsetRight()),
                Math.max(insets.getSystemWindowInsetBottom(),cut==null?0:cut.getSafeInsetBottom()));
            return insets;
        }
        @Override protected void onSizeChanged(int w,int h,int oldW,int oldH){
            super.onSizeChanged(w,h,oldW,oldH);
            // Old pointer coordinates no longer belong to this drawable.
            if(running && oldW>0 && oldH>0 && (w!=oldW||h!=oldH)){active(false);active(true);}
        }
        void measureCourt(){
            int w=Math.max(0,getWidth()-getPaddingLeft()-getPaddingRight());
            int h=Math.max(0,getHeight()-getPaddingTop()-getPaddingBottom());
            float scale=Math.min(w/(float)width,h/(float)height),dw=width*scale,dh=height*scale;
            float x=getPaddingLeft()+(w-dw)*0.5f,y=getPaddingTop()+(h-dh)*0.5f;court.set(x,y,x+dw,y+dh);
        }
        @Override protected void onDraw(Canvas canvas){
            super.onDraw(canvas);canvas.drawColor(0xff0b100f);if(!running||owner==0)return;
            measureCourt();
            if(court.isEmpty()){previous=0;return;}
            long now=SystemClock.elapsedRealtimeNanos();int us=previous==0?0:(int)Math.min(250000,Math.max(0,(now-previous)/1000));
            previous=now;
            if(!nFrame(owner,us,pixels)){active(false);setContentDescription("Sprout game refused the frame");return;}
            image.setPixels(pixels,0,width,0,0,width,height);canvas.drawBitmap(image,null,court,nearest);
            postInvalidateOnAnimation();
        }
        @Override protected void onDetachedFromWindow(){if(owner!=0)nActive(owner,false);contacts.clear();previous=0;super.onDetachedFromWindow();}
        @Override protected void onAttachedToWindow(){super.onAttachedToWindow();if(owner!=0&&running)active(true);}
        void input(MotionEvent e,int index,int action){
            int id=e.getPointerId(index);float x=e.getX(index),y=e.getY(index);
            if(action==0){if(!court.contains(x,y)||contacts.size()>=8)return;contacts.put(id,true);}
            else if(!contacts.get(id))return;
            int vx=Math.min(width-1,Math.max(0,(int)((x-court.left)*width/court.width())));
            int vy=Math.min(height-1,Math.max(0,(int)((y-court.top)*height/court.height())));
            nTouch(owner,action,id,vx,vy);if(action>=2)contacts.delete(id);
        }
        @Override public boolean onTouchEvent(MotionEvent e){
            if(!running||owner==0)return false;measureCourt();int action=e.getActionMasked();
            if(action==MotionEvent.ACTION_CANCEL){for(int i=contacts.size()-1;i>=0;i--)nTouch(owner,3,contacts.keyAt(i),0,0);contacts.clear();return true;}
            if(court.isEmpty())return false;
            if(action==MotionEvent.ACTION_DOWN||action==MotionEvent.ACTION_POINTER_DOWN)input(e,e.getActionIndex(),0);
            else if(action==MotionEvent.ACTION_MOVE){for(int i=0;i<e.getPointerCount();i++)input(e,i,1);}
            else if(action==MotionEvent.ACTION_UP||action==MotionEvent.ACTION_POINTER_UP){input(e,e.getActionIndex(),2);if(action==MotionEvent.ACTION_UP)performClick();}
            return true;
        }
        @Override public boolean performClick(){super.performClick();return true;}
    }
}
