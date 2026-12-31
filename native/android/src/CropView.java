package app.allwallpeper.gallery;

import android.content.Context;
import android.graphics.*;
import android.view.*;
import android.widget.ImageView;

// Store a crop in source pixels so wallpaper placement is independent of the UI.
final class CropView extends ImageView {
    interface Listener { void step(int direction); }
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final float density = getResources().getDisplayMetrics().density;
    private final RectF window = new RectF();
    private final Point display = new Point();
    private final GestureDetector gestures;
    private final ScaleGestureDetector scale;
    private int width, height;
    private float centerX, centerY, zoom = 1;
    private boolean editing, fit;
    private final Matrix transform = new Matrix();

    CropView(Context context, Listener listener) {
        super(context);
        setScaleType(ScaleType.MATRIX);
        context.getSystemService(WindowManager.class).getDefaultDisplay().getRealSize(display);
        gestures = new GestureDetector(context, new GestureDetector.SimpleOnGestureListener() {
            @Override public boolean onDown(MotionEvent e) { return true; }
            @Override public boolean onSingleTapUp(MotionEvent e) {
                return !editing && performClick();
            }
            @Override public boolean onScroll(MotionEvent a, MotionEvent b, float dx, float dy) {
                if (!editing || scale.isInProgress() || window.isEmpty()) return false;
                float factor = cropWidth()/window.width();
                centerX += dx*factor;
                centerY += dy*factor;
                update();
                return true;
            }
            @Override public boolean onFling(MotionEvent a, MotionEvent b, float vx, float vy) {
                if (editing || a == null || Math.abs(vx) < Math.abs(vy) ||
                    Math.abs(a.getX()-b.getX()) < 42*density) return false;
                listener.step(vx < 0 ? 1 : -1);
                return true;
            }
        });
        scale = new ScaleGestureDetector(context, new ScaleGestureDetector.SimpleOnScaleGestureListener() {
            @Override public boolean onScale(ScaleGestureDetector detector) {
                if (!editing || window.isEmpty()) return false;
                float old = cropWidth();
                zoom = Math.max(1f, Math.min(6f, zoom*detector.getScaleFactor()));
                float delta = (old-cropWidth())/window.width();
                centerX += (detector.getFocusX()-window.centerX())*delta;
                centerY += (detector.getFocusY()-window.centerY())*delta;
                update();
                return true;
            }
        });
        setOnClickListener(v -> { fit = !fit; update(); });
        setContentDescription("Примерка. Коснитесь для просмотра целиком, смахните для смены обоев");
    }
    void photo(Bitmap bitmap) {
        if (bitmap != null) bitmap.setDensity(Bitmap.DENSITY_NONE);
        setImageBitmap(bitmap);
        width = bitmap == null ? 0 : bitmap.getWidth();
        height = bitmap == null ? 0 : bitmap.getHeight();
        editing = false;
        reset();
    }
    void reset() {
        centerX = width/2f; centerY = height/2f; zoom = 1;
        fit = false; update();
    }
    void edit(boolean mode) { editing = mode; fit = false; update(); }
    private float cropWidth() { return Math.min(width, height*display.x/(float)display.y)/zoom; }
    private float cropHeight() { return Math.min(height, width*display.y/(float)display.x)/zoom; }
    Rect crop() {
        int w = Math.max(1, Math.round(cropWidth())), h = Math.max(1, Math.round(cropHeight()));
        int x = Math.max(0,Math.min(width-w,Math.round(centerX-w/2f)));
        int y = Math.max(0,Math.min(height-h,Math.round(centerY-h/2f)));
        return new Rect(x,y,x+w,y+h);
    }
    private void update() {
        if (width == 0 || getWidth() == 0 || getHeight() == 0) return;
        float w = cropWidth(), h = cropHeight();
        centerX = Math.max(w/2,Math.min(width-w/2,centerX));
        centerY = Math.max(h/2,Math.min(height-h/2,centerY));
        float x = getWidth()/2f, y = getHeight()/2f;
        float s = Math.max(getWidth()/w,getHeight()/h);
        if (editing) {
            s = .94f * Math.min(getWidth()/w,getHeight()/h);
            window.set(x-w*s/2,y-h*s/2,x+w*s/2,y+h*s/2);
        } else {
            float pad = 11*density;
            window.set(pad,55*density,getWidth()-pad,getHeight()-pad);
        }
        if (fit) s = Math.min(getWidth()/(float)width, getHeight()/(float)height);
        transform.setScale(s,s);
        transform.postTranslate(x-s*(fit ? width/2f : centerX), y-s*(fit ? height/2f : centerY));
        setImageMatrix(transform);
        invalidate();
    }
    @Override protected void onSizeChanged(int w, int h, int oldW, int oldH) {
        super.onSizeChanged(w,h,oldW,oldH); update();
    }
    @Override public boolean onTouchEvent(MotionEvent event) {
        if (editing) scale.onTouchEvent(event);
        gestures.onTouchEvent(event);
        return true;
    }
    @Override protected void onDraw(Canvas c) {
        super.onDraw(c);
        if (fit || width == 0 || window.isEmpty()) return;
        if (editing) {
            c.save();
            c.clipOutRect(window);
            c.drawColor(0xbb000000); c.restore();
            paint.setColor(0x77ffffff); paint.setStrokeWidth(1);
            for (int i=1;i<3;i++) {
                float x=window.left+window.width()*i/3, y=window.top+window.height()*i/3;
                c.drawLine(x,window.top,x,window.bottom,paint);
                c.drawLine(window.left,y,window.right,y,paint);
            }
        }
        paint.setColor(Color.WHITE); paint.setStrokeWidth(1.25f*density);
        for (int i=0;i<4;i++) {
            float x=i%2==0 ? window.left : window.right, y=i<2 ? window.top : window.bottom;
            c.drawLine(x,y,x+(i%2==0 ? 10 : -10)*density,y,paint);
            c.drawLine(x,y,x,y+(i<2 ? 10 : -10)*density,paint);
        }
    }
}
