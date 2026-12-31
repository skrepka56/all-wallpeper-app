package app.allwallpeper.gallery;

import android.graphics.*;
import android.graphics.drawable.Drawable;

// Icons share a 24-unit grid. No icon fonts or external resources.
final class Glyph extends Drawable {
    static final int GRID=0, FOLDER=1, HEART=2, SEARCH=3, ADJUST=4,
        DOWN=5, BACK=6, CROP=7, CLOSE=8, LIKED=9;
    private final int kind;
    private final Paint pen = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path();
    Glyph(int kind, int color, int size) {
        this.kind = kind;
        setBounds(0, 0, size, size);
        pen.setColor(color);
        pen.setStrokeWidth(1.9f);
        pen.setStyle(Paint.Style.STROKE);
        pen.setStrokeJoin(Paint.Join.ROUND);
        pen.setStrokeCap(Paint.Cap.ROUND);
        if (kind == HEART || kind == LIKED) {
            path.moveTo(12, 21);
            path.lineTo(3.8f, 13);
            path.cubicTo(-2.7f, 6.4f, 6.5f, -1.6f, 12, 5.7f);
            path.cubicTo(17.5f, -1.6f, 26.7f, 6.4f, 20.2f, 13);
            path.close();
            if (kind == LIKED) pen.setStyle(Paint.Style.FILL_AND_STROKE);
        } else if (kind == FOLDER) {
            path.moveTo(2, 4); path.lineTo(9, 4); path.lineTo(12, 7);
            path.lineTo(22, 7); path.lineTo(22, 20); path.lineTo(2, 20); path.close();
        }
    }
    @Override public void draw(Canvas c) {
        Rect b = getBounds();
        c.save();
        c.translate(b.left, b.top);
        c.scale(b.width()/24f, b.height()/24f);
        switch (kind) {
            case GRID:
                for (int x : new int[]{3,14}) for (int y : new int[]{3,14}) c.drawRect(x,y,x+7,y+7,pen);
                break;
            case SEARCH:
                c.drawCircle(10,10,8,pen); c.drawLine(16,16,22,22,pen); break;
            case ADJUST:
                c.drawLine(1,6,13,6,pen); c.drawLine(19,6,23,6,pen); c.drawCircle(16,6,3,pen);
                c.drawLine(1,18,5,18,pen); c.drawLine(11,18,23,18,pen); c.drawCircle(8,18,3,pen);
                break;
            case DOWN:
                c.drawLine(5,9,12,16,pen); c.drawLine(12,16,19,9,pen); break;
            case BACK:
                c.drawLine(2,12,22,12,pen); c.drawLine(2,12,9,5,pen); c.drawLine(2,12,9,19,pen); break;
            case CLOSE:
                c.drawLine(5,5,19,19,pen); c.drawLine(19,5,5,19,pen); break;
            case CROP:
                c.drawLine(6,1,6,18,pen); c.drawLine(6,18,23,18,pen);
                c.drawLine(1,6,18,6,pen); c.drawLine(18,6,18,23,pen); break;
            default: c.drawPath(path, pen);
        }
        c.restore();
    }
    @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
    @Override public void setAlpha(int a) { pen.setAlpha(a); invalidateSelf(); }
    @Override public void setColorFilter(ColorFilter f) { pen.setColorFilter(f); invalidateSelf(); }
}
