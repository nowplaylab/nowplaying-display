package com.nowplaylab.nowplaying;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.view.View;

/** Небольшая карта цветов обложки. В кадре меняется только видимый участок. */
final class CoverFlowView extends View {
    private static final int W = 128, H = 96;
    private final Paint paint = new Paint(Paint.FILTER_BITMAP_FLAG);
    private final RectF area = new RectF();
    private Bitmap current, previous;
    private int opacity;
    private long lastTick, motion, fadeStart;

    CoverFlowView(Context context) {
        super(context);
    }

    private static void spot(Canvas canvas, Paint brush, float x, float y, float radius, int color) {
        brush.setShader(new RadialGradient(x, y, radius, color, color & 0xffffff,
                Shader.TileMode.CLAMP));
        canvas.drawPaint(brush);
    }

    void setPalette(int[] colors) {
        Bitmap next = Bitmap.createBitmap(W, H, Bitmap.Config.ARGB_8888);
        next.setHasAlpha(false);
        Canvas canvas = new Canvas(next);
        canvas.drawColor(0xff090910);
        Paint brush = new Paint();
        spot(canvas, brush, 37, 28, 62, colors[0]);
        spot(canvas, brush, 84, 66, 58, colors[2]);
        spot(canvas, brush, 88, 18, 48, colors[1]);
        spot(canvas, brush, 28, 82, 45, colors[1]);
        previous = current;
        opacity = 0;
        current = next;
        fadeStart = android.os.SystemClock.elapsedRealtime();
        setBackgroundDrawable(null);
        invalidate();
    }

    void clearFlow() {
        current = previous = null;
        lastTick = 0;
    }

    // При прокрутке оставляем область фона неизменной, чтобы не обновлять весь экран.
    // После прокрутки продолжаем с той же точки без скачка.
    void tick(long now, boolean moving, boolean scrolling) {
        if (current == null) return;
        if (scrolling && previous == null) {
            lastTick = 0;
            return;
        }
        if (moving && lastTick != 0) motion += Math.min(150, now - lastTick);
        lastTick = moving ? now : 0;
        if (previous != null) {
            long age = now - fadeStart;
            if (age >= 1200) previous = null;
            else opacity = (int) (255 * age / 1200);
            invalidate();
        } else if (moving) {
            invalidate();
        }
    }

    @Override protected void onDraw(Canvas canvas) {
        if (current == null) return;
        float w = getWidth(), h = getHeight();
        float left = -w * (0.32f + 0.30f * (float) Math.sin(motion / 4200.0));
        float top = -h * (0.42f + 0.40f * (float) Math.cos(motion / 3300.0));
        area.set(left, top, left + w * 1.64f, top + h * 1.84f);
        paint.setAlpha(255);
        if (previous != null) {
            canvas.drawBitmap(previous, null, area, paint);
            paint.setAlpha(opacity);
        }
        canvas.drawBitmap(current, null, area, paint);
    }
}
