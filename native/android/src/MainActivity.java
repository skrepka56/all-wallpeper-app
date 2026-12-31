package io.github.skrepka56.wallpeper;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.net.http.HttpResponseCache;
import android.os.Bundle;
import android.text.*;
import android.util.LruCache;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;
import io.github.skrepka56.wallpeper.Catalog.Photo;

public final class MainActivity extends Activity {
    private static final int BG = 0xff101214, PANEL = 0xff1d2125, WHITE = 0xfff5f8f7;
    private static final int MUTED = 0xffacb6be, MINT = 0xffb9f3ca, INK = 0xff143728;
    private final Map<String, String> folders = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
    private final List<Photo> picks = new ArrayList<>(), visible = new ArrayList<>();
    private final Map<String, Photo> likes = new LinkedHashMap<>();
    private final Map<String, List<Photo>> listings = new LinkedHashMap<String, List<Photo>>(4, .75f, true) {
        protected boolean removeEldestEntry(Map.Entry<String,List<Photo>> entry) { return size() > 3; }
    };
    private final Set<String> partial = new HashSet<>();
    private final ExecutorService directory = Executors.newFixedThreadPool(2);
    private final ExecutorService full = Executors.newSingleThreadExecutor();
    private final ThreadPoolExecutor thumbs = new ThreadPoolExecutor(3, 3, 0L, TimeUnit.MILLISECONDS,
        new LinkedBlockingQueue<>(48), new ThreadPoolExecutor.DiscardOldestPolicy());
    private final LruCache<String, Bitmap> small = new LruCache<String, Bitmap>(
            (int)Math.min(24, Runtime.getRuntime().maxMemory() / (10 * Catalog.MB)) * Catalog.MB) {
        protected int sizeOf(String path, Bitmap b) { return b.getByteCount(); }
    };

    private List<Photo> active = picks;
    private String collection = "", note = "";
    private boolean saved;
    private Future<?> directoryTask;
    private int revision;
    private GridView grid;
    private EditText query;
    private TextView choose, heart, status;
    private final Cards adapter = new Cards();

    private int dp(float px) { return Math.round(px * getResources().getDisplayMetrics().density); }
    private GradientDrawable shape(int fill, int radius) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(fill);
        d.setCornerRadius(dp(radius));
        return d;
    }
    private LinearLayout line(boolean vertical) {
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(vertical ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
        l.setGravity(Gravity.CENTER_VERTICAL);
        return l;
    }
    private TextView text(String value, int sp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextColor(color);
        t.setTextSize(sp);
        t.setGravity(Gravity.CENTER_VERTICAL);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }
    private TextView button(String label, boolean primary) {
        TextView t = text(label, 15, primary ? INK : WHITE, true);
        t.setGravity(Gravity.CENTER);
        t.setBackground(shape(primary ? MINT : PANEL, 15));
        t.setPadding(dp(10), dp(7), dp(10), dp(7));
        t.setMinHeight(dp(46));
        t.setFocusable(true);
        t.setClickable(true);
        t.setEllipsize(TextUtils.TruncateAt.END);
        t.setMaxLines(1);
        return t;
    }
    private EditText input(String hint) {
        EditText e = new EditText(this);
        e.setSingleLine(true);
        e.setTextSize(15);
        e.setTextColor(WHITE);
        e.setHintTextColor(MUTED);
        e.setHint(hint);
        e.setImeOptions(EditorInfo.IME_ACTION_DONE);
        e.setPadding(dp(14), 0, dp(14), 0);
        e.setBackground(shape(PANEL, 14));
        return e;
    }
    private void changed(EditText edit, Runnable action) {
        edit.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int a, int b, int c) {}
            public void onTextChanged(CharSequence s, int a, int b, int c) {}
            public void afterTextChanged(Editable e) { action.run(); }
        });
    }
    private void insets(View v) {
        v.setBackgroundColor(BG);
        v.setPadding(dp(15), dp(12), dp(15), dp(10));
        v.setOnApplyWindowInsetsListener((view, i) -> {
            view.setPadding(dp(15) + i.getSystemWindowInsetLeft(), dp(12) + i.getSystemWindowInsetTop(),
                dp(15) + i.getSystemWindowInsetRight(), dp(10) + i.getSystemWindowInsetBottom());
            return i;
        });
    }
    private boolean alive() { return !isFinishing() && !isDestroyed(); }
    private void ui(Runnable action) { runOnUiThread(() -> { if (alive()) action.run(); }); }
    private String error(Exception ex) {
        if (ex.getClass() == IOException.class && ex.getMessage() != null) return ex.getMessage();
        if (ex instanceof SecurityException) return "На устройстве запрещена смена обоев.";
        return "Не удалось загрузить данные. Проверьте подключение и повторите.";
    }
    private void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_LONG).show(); }
    private void readCatalog() {
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(getAssets().open("catalog.json"), "UTF-8"))) {
            StringBuilder src = new StringBuilder();
            String l;
            while ((l = reader.readLine()) != null) src.append(l);
            JSONObject catalog = new JSONObject(src.toString());
            JSONArray dirs = catalog.getJSONArray("folders"), examples = catalog.getJSONArray("chosen");
            for (int i = 0; i < dirs.length(); i++) {
                JSONObject d = dirs.getJSONObject(i);
                folders.put(d.getString("path"), d.getString("sha"));
            }
            for (int i = 0; i < examples.length(); i++) picks.add(Photo.from(examples.getJSONArray(i)));
        } catch (IOException | JSONException ex) { toast("Стартовый каталог не найден. Загружаем с GitHub…"); }
        try {
            JSONArray items = new JSONArray(getPreferences(MODE_PRIVATE).getString("favorites", "[]"));
            for (int i = 0; i < items.length(); i++) {
                Photo p = Photo.from(items.getJSONArray(i));
                likes.put(p.path, p);
            }
        } catch (JSONException ex) { toast("Не удалось прочитать избранное."); }
        try {
            if (HttpResponseCache.getInstalled() == null)
                HttpResponseCache.install(new File(getCacheDir(), "network"), 80L * Catalog.MB);
        } catch (IOException ignored) { /* A disk cache is optional. */ }
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        readCatalog();
        LinearLayout content = line(true);
        insets(content);
        LinearLayout top = line(false);
        ImageView icon = new ImageView(this);
        icon.setImageResource(R.drawable.app_icon);
        top.addView(icon, dp(36), dp(36));
        TextView title = text("All Wallpeper", 21, WHITE, true);
        title.setPadding(dp(9), 0, 0, 0);
        title.setMaxLines(1);
        top.addView(title, new LinearLayout.LayoutParams(0, -2, 1f));
        TextView refresh = button("↻", false);
        refresh.setTextSize(23);
        refresh.setContentDescription("Обновить каталог");
        refresh.setOnClickListener(v -> reload(true));
        top.addView(refresh, dp(46), dp(46));
        content.addView(top, -1, -2);
        LinearLayout select = line(false);
        select.setPadding(0, dp(12), 0, dp(9));
        choose = button("", false);
        choose.setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
        choose.setOnClickListener(v -> picker());
        select.addView(choose, new LinearLayout.LayoutParams(0, dp(48), 1));
        heart = button("", false);
        heart.setOnClickListener(v -> { saved = !saved; openCollection(); });
        LinearLayout.LayoutParams hp = new LinearLayout.LayoutParams(-2, dp(48));
        hp.leftMargin = dp(8);
        select.addView(heart, hp);
        content.addView(select, -1, -2);
        query = input("Поиск в подборке");
        query.setOnEditorActionListener((field, action, event) -> {
            if (action != EditorInfo.IME_ACTION_DONE) return false;
            hideKeyboard();
            return true;
        });
        changed(query, this::filter);
        content.addView(query, -1, dp(46));
        status = text("", 13, MUTED, false);
        status.setPadding(dp(2), dp(10), 0, dp(10));
        content.addView(status, -1, -2);
        grid = new GridView(this);
        int width = getResources().getConfiguration().screenWidthDp;
        grid.setNumColumns(Math.max(2, Math.min(6, width / 175)));
        grid.setHorizontalSpacing(dp(10));
        grid.setVerticalSpacing(dp(12));
        grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);
        grid.setSelector(new ColorDrawable(Color.TRANSPARENT));
        grid.setAdapter(adapter);
        grid.setOnItemClickListener((parent, view, pos, id) -> preview(visible.get(pos)));
        content.addView(grid, new LinearLayout.LayoutParams(-1, 0, 1));
        content.setFocusableInTouchMode(true);
        content.requestFocus();
        setContentView(content);
        if (state != null) {
            saved = state.getBoolean("saved");
            collection = state.getString("collection", "");
        }
        openCollection();
        if (state != null) query.setText(state.getString("q", ""));
        reload(false);
    }
    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putString("collection", collection);
        out.putBoolean("saved", saved);
        out.putString("q", query.getText().toString());
    }
    @Override protected void onDestroy() {
        directory.shutdownNow(); thumbs.shutdownNow(); full.shutdownNow();
        small.evictAll();
        super.onDestroy();
    }
    private void hideKeyboard() {
        getSystemService(InputMethodManager.class).hideSoftInputFromWindow(query.getWindowToken(), 0);
        query.clearFocus();
    }
    private void reload(boolean manual) {
        if (manual) toast("Обновляем каталог…");
        directory.submit(() -> {
            try {
                Catalog.Listing result = Catalog.list("", "");
                if (result.folders.isEmpty() || result.partial) throw new IOException("GitHub вернул неполный каталог.");
                ui(() -> {
                    folders.clear();
                    folders.putAll(result.folders);
                    if (manual) {
                        if (!folders.containsKey(collection)) collection = "";
                        listings.clear();
                        partial.clear();
                        openCollection();
                    } else if (!saved && collection.isEmpty()) updateStatus();
                });
            } catch (Exception ex) {
                ui(() -> { if (manual) toast(error(ex)); else if (!saved && collection.isEmpty()) {
                    status.setText("Сохранённый список · " + folders.size() + " коллекций");
                }});
            }
        });
    }
    private void picker() {
        hideKeyboard();
        List<String> names = new ArrayList<>();
        names.add("Стартовая подборка");
        for (String dir : folders.keySet()) names.add(dir.replace("--", " / "));
        ArrayAdapter<String> choices = new ArrayAdapter<>(this, android.R.layout.simple_list_item_1, names);
        LinearLayout panel = line(true);
        panel.setPadding(dp(12),dp(10),dp(12),0);
        EditText search = input("Найти коллекцию");
        changed(search, () -> choices.getFilter().filter(search.getText()));
        ListView rows = new ListView(this);
        rows.setAdapter(choices);
        panel.addView(search, -1, dp(48));
        panel.addView(rows, -1, -2);
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle("Коллекции · " + folders.size())
            .setView(panel).setNegativeButton("Отмена", null).create();
        rows.setOnItemClickListener((a, v, pos, id) -> {
            String name = choices.getItem(pos);
            collection = name.equals("Стартовая подборка") ? "" : name.replace(" / ", "--");
            saved = false;
            dialog.dismiss();
            openCollection();
        });
        dialog.show();
    }
    private void openCollection() {
        if (directoryTask != null) directoryTask.cancel(true);
        final int id = ++revision;
        final String dir = collection, sha = folders.get(dir);
        hideKeyboard();
        choose.setText((saved ? "Избранное" : dir.isEmpty() ? "Стартовая подборка" : dir.replace("--", " / ")) + "  ▾");
        heart.setTextColor(saved ? MINT : WHITE);
        query.setText("");
        note = "";
        if (saved || dir.isEmpty()) {
            active = picks;
        } else if (sha == null) {
            active = Collections.emptyList();
            note = "Коллекция недоступна. Обновите список.";
        } else if (listings.containsKey(sha)) {
            active = listings.get(sha);
        } else {
            active = Collections.emptyList();
            note = "Загружаем список изображений…";
            directoryTask = directory.submit(() -> {
                try {
                    Catalog.Listing result = Catalog.list(dir, sha);
                    ui(() -> {
                        if (id != revision) return;
                        listings.put(sha, result.photos);
                        if (result.partial) partial.add(sha);
                        active = result.photos;
                        note = "";
                        filter();
                    });
                } catch (Exception ex) {
                    ui(() -> { if (id == revision) { note = error(ex); filter(); } });
                }
            });
        }
        filter();
    }
    private void updateStatus() {
        if (!note.isEmpty()) status.setText(note);
        else if (saved && likes.isEmpty()) status.setText("Коснитесь сердца на карточке обоев.");
        else if (visible.isEmpty()) status.setText("Нет совпадений. Попробуйте другую подборку.");
        else if (saved) status.setText("В избранном · " + visible.size());
        else status.setText("Изображений · " + visible.size() + (collection.isEmpty()
            ? "     Коллекций · " + folders.size() : partial.contains(folders.get(collection)) ? "   Показана часть" : ""));
        heart.setText("♥  " + likes.size());
        heart.setContentDescription(saved ? "Вернуться в галерею" : "Избранное");
    }
    private void filter() {
        String q = query.getText().toString().trim().toLowerCase(Locale.ROOT);
        visible.clear();
        Collection<Photo> source = saved ? likes.values() : active;
        for (Photo p : source) if (q.isEmpty() || p.path.toLowerCase(Locale.ROOT).contains(q) ||
                p.title.toLowerCase(Locale.ROOT).contains(q)) visible.add(p);
        adapter.notifyDataSetChanged();
        grid.setSelection(0);
        updateStatus();
    }
    private void toggle(Photo p) {
        if (likes.containsKey(p.path)) likes.remove(p.path);
        else likes.put(p.path, p);
        JSONArray list = new JSONArray();
        for (Photo f : likes.values()) list.put(f.json());
        getPreferences(MODE_PRIVATE).edit().putString("favorites", list.toString()).apply();
        if (saved) filter();
        else { adapter.notifyDataSetChanged(); updateStatus(); }
    }

    private final class Card {
        final LinearLayout box = line(true);
        final ImageView image = new ImageView(MainActivity.this);
        final TextView place = text("", 13, MUTED, false);
        final TextView title = text("", 15, WHITE, true);
        final TextView sub = text("", 12, MUTED, false);
        final TextView favorite = button("", false);
        Photo photo;
        Future<?> task;
        Card() {
            FrameLayout frame = new FrameLayout(MainActivity.this);
            frame.setBackground(shape(PANEL, 16));
            frame.setClipToOutline(true);
            place.setGravity(Gravity.CENTER);
            place.setPadding(dp(8),dp(10),dp(8),0);
            frame.addView(place, -1, -1);
            image.setScaleType(ImageView.ScaleType.CENTER_CROP);
            frame.addView(image,-1,-1);
            favorite.setBackground(shape(0xbb101214, 24));
            favorite.setTextSize(21);
            favorite.setPadding(0,0,0,0);
            favorite.setFocusable(false);
            FrameLayout.LayoutParams fp = new FrameLayout.LayoutParams(dp(42),dp(42),Gravity.TOP | Gravity.END);
            fp.setMargins(0, dp(6), dp(6), 0);
            frame.addView(favorite,fp);
            favorite.setOnClickListener(v -> toggle(photo));
            int width = Math.max(dp(136), grid.getColumnWidth());
            box.addView(frame, -1, Math.min(dp(272), (int)(width * 1.12)));
            for (TextView t : new TextView[]{title, sub}) {
                t.setSingleLine(true);
                t.setEllipsize(TextUtils.TruncateAt.END);
                box.addView(t,-1,-2);
            }
            title.setPadding(dp(2),dp(7),dp(2),dp(2));
            sub.setPadding(dp(2),0,dp(2),dp(2));
            box.setTag(this);
        }
        void bind(Photo p) {
            photo = p;
            boolean liked = likes.containsKey(p.path);
            title.setText(p.title);
            sub.setText(p.source().split(" / ",2)[0] + " · " + p.size());
            favorite.setText(liked ? "♥" : "♡");
            favorite.setTextColor(liked ? MINT : WHITE);
            favorite.setContentDescription((liked ? "Убрать из избранного " : "В избранное ") + p.title);
            image.setContentDescription("Открыть " + p.title);
            if (task != null) task.cancel(true);
            Bitmap cached = small.get(p.path);
            image.setImageBitmap(cached);
            place.setText("");
            if (cached != null) return;
            if (p.bytes > 3L * Catalog.MB) {
                place.setText("Открыть\n" + p.size());
                return;
            }
            place.setText("Загрузка…");
            task = thumbs.submit(() -> {
                try {
                    Bitmap thumb = Catalog.image(getCacheDir(), p, true);
                    small.put(p.path,thumb);
                    ui(() -> { if (photo == p) { image.setImageBitmap(thumb); place.setText(""); } });
                } catch (Exception ex) {
                    if (!Thread.currentThread().isInterrupted())
                        ui(() -> { if (photo == p && small.get(p.path) == null) place.setText("Открыть фото"); });
                }
            });
        }
    }
    private final class Cards extends BaseAdapter {
        @Override public int getCount() { return visible.size(); }
        @Override public Photo getItem(int pos) { return visible.get(pos); }
        @Override public long getItemId(int pos) { return pos; }
        @Override public View getView(int pos, View recycled, ViewGroup parent) {
            Card card = recycled == null ? new Card() : (Card)recycled.getTag();
            card.bind(getItem(pos));
            return card.box;
        }
    }

    private void preview(Photo p) {
        hideKeyboard();
        Dialog d = new Dialog(this, android.R.style.Theme_Material_NoActionBar);
        LinearLayout wrap = line(true);
        insets(wrap);
        LinearLayout head = line(false);
        TextView back = button("‹", false);
        back.setTextSize(26);
        back.setContentDescription("Назад");
        back.setOnClickListener(v -> d.dismiss());
        head.addView(back, dp(46), dp(46));
        TextView name = text(p.title,18,WHITE,true);
        name.setEllipsize(TextUtils.TruncateAt.END);
        name.setSingleLine(true);
        name.setPadding(dp(12),0,dp(8),0);
        head.addView(name,new LinearLayout.LayoutParams(0,-2,1));
        TextView like = button(likes.containsKey(p.path) ? "♥" : "♡",false);
        like.setTextColor(MINT);
        like.setTextSize(20);
        like.setContentDescription("Избранное");
        like.setOnClickListener(v -> {toggle(p); like.setText(likes.containsKey(p.path) ? "♥" : "♡");});
        head.addView(like,dp(46),dp(46));
        wrap.addView(head,-1,-2);
        ImageView big = new ImageView(this);
        big.setBackground(shape(PANEL, 20));
        big.setClipToOutline(true);
        big.setImageBitmap(small.get(p.path));
        big.setScaleType(ImageView.ScaleType.CENTER_CROP);
        big.setContentDescription("Примерка. Коснитесь, чтобы увидеть целиком");
        big.setOnClickListener(v -> big.setScaleType(big.getScaleType() == ImageView.ScaleType.CENTER_CROP
            ? ImageView.ScaleType.FIT_CENTER : ImageView.ScaleType.CENTER_CROP));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1,0,1);
        lp.topMargin=dp(12);
        wrap.addView(big,lp);
        TextView details = text("Загрузка · " + p.size(),14,MUTED,false);
        details.setPadding(0,dp(8),0,dp(8));
        details.setMaxLines(3);
        wrap.addView(details,-1,-2);
        TextView apply = button("Установить обои",true);
        apply.setEnabled(false); apply.setAlpha(.5f);
        wrap.addView(apply,-1,dp(54));
        d.setContentView(wrap);
        d.show();
        Future<?> request = full.submit(() -> {
            try {
                Bitmap b = Catalog.image(getCacheDir(),p,false);
                ui(() -> {
                    if (!d.isShowing()) return;
                    big.setImageBitmap(b);
                    details.setText(p.source() + " · " + p.size() + "\nКоснитесь фото для просмотра целиком");
                    apply.setEnabled(true); apply.setAlpha(1f);
                    apply.setOnClickListener(v -> destination(d,b,details,apply));
                });
            } catch (Exception ex) {
                ui(() -> {
                    if (!d.isShowing()) return;
                    details.setText(error(ex));
                    apply.setText("Попробовать снова");
                    apply.setEnabled(true); apply.setAlpha(1f);
                    apply.setOnClickListener(v -> { d.dismiss(); preview(p); });
                });
            }
        });
        d.setOnDismissListener(v -> {request.cancel(true); big.setImageDrawable(null);});
    }

    private void destination(Dialog preview, Bitmap b, TextView details, TextView apply) {
        String[] options = {"Главный экран", "Экран блокировки", "Оба экрана"};
        int[] flags = {WallpaperManager.FLAG_SYSTEM, WallpaperManager.FLAG_LOCK,
            WallpaperManager.FLAG_SYSTEM | WallpaperManager.FLAG_LOCK};
        new AlertDialog.Builder(this).setTitle("Куда установить обои?").setItems(options, (d,i) ->
            new AlertDialog.Builder(this).setTitle("Заменить обои?")
                .setMessage(options[i] + ". Изображение будет обрезано по центру под размер экрана.")
                .setNegativeButton("Отмена", null)
                .setPositiveButton("Установить", (v,n) -> applyWallpaper(preview,b,details,apply,flags[i]))
                .show()
        ).setNegativeButton("Отмена", null).show();
    }
    private void applyWallpaper(Dialog dialog, Bitmap b, TextView details, TextView apply, int flags) {
        WallpaperManager service = WallpaperManager.getInstance(this);
        if (!service.isWallpaperSupported() || !service.isSetWallpaperAllowed()) {
            details.setText("Система запрещает смену обоев."); return;
        }
        Point screen = new Point();
        getWindowManager().getDefaultDisplay().getRealSize(screen);
        int w = b.getWidth(), h = b.getHeight();
        int cw = Math.max(1, Math.min(w, (int)((long)h * screen.x / Math.max(1, screen.y))));
        int ch = Math.max(1, Math.min(h, (int)((long)w * screen.y / Math.max(1, screen.x))));
        int x = (w-cw)/2, y = (h-ch)/2;
        Rect crop = new Rect(x,y,x+cw,y+ch);
        apply.setEnabled(false);
        apply.setText("Установка…");
        full.submit(() -> {
            try {
                int screenFlag = flags == WallpaperManager.FLAG_LOCK
                    ? WallpaperManager.FLAG_LOCK : WallpaperManager.FLAG_SYSTEM;
                int previous = service.getWallpaperId(screenFlag);
                int changed = service.setBitmap(b, crop, false, flags);
                if (changed <= 0) throw new IOException("Система не приняла обои.");
                // Refreshing the system palette can recreate the activity and clear the status label.
                // Report only the system wallpaper numbers, never a file name or image.
                int actual = service.getWallpaperId(screenFlag);
                android.util.Log.i("AllWallpeper", "Wallpaper IDs " + previous + " " + changed + " " + actual);
                ui(() -> { dialog.dismiss(); status.setText("Обои установлены"); toast("Обои установлены"); });
            } catch (IOException | RuntimeException | OutOfMemoryError ex) {
                ui(() -> {
                    String msg = "Не удалось установить обои. Проверьте разрешения и настройки устройства.";
                    if (!dialog.isShowing()) toast(msg);
                    details.setText(msg);
                    apply.setEnabled(true);
                    apply.setText("Установить обои");
                });
            }
        });
    }
}
