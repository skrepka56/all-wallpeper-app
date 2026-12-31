package app.allwallpeper.gallery;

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
import app.allwallpeper.gallery.Catalog.Photo;

public final class MainActivity extends Activity {
    private static final int BG = 0xff0b0b0b, PANEL = 0xff202020, WHITE = 0xfffafafa;
    private static final int MUTED = 0xffb9b9b9, ORANGE = 0xffff6b09, INK = 0xff090909;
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
    private TextView choose, status;
    private final TextView[] tabs = new TextView[3];
    private final String[] order = {"Как в каталоге", "По названию", "Сначала лёгкие", "Сначала крупные"};
    private int sort;
    private String selected = "";
    private Glyph glyph(int kind, int color, int size) { return new Glyph(kind, color, dp(size)); }
    private TextView tool(int kind, String hint, Runnable action) {
        TextView t = text("", 0, WHITE, false);
        t.setGravity(Gravity.CENTER);
        t.setPadding(0,dp(12),0,0);
        t.setContentDescription(hint);
        t.setFocusable(true);
        t.setBackground(new RippleDrawable(android.content.res.ColorStateList.valueOf(0x55ffffff), null, shape(WHITE,24)));
        t.setCompoundDrawables(null, glyph(kind, WHITE, 23), null, null);
        t.setOnClickListener(v -> action.run());
        return t;
    }
    private void tabs() {
        int current = saved ? 2 : collection.isEmpty() ? 0 : 1;
        for (int i=0;i<tabs.length;i++) {
            int color = i==current ? ORANGE : WHITE;
            tabs[i].setSelected(i==current);
            tabs[i].setTextColor(color);
            tabs[i].setCompoundDrawables(null,glyph(i,color,21),null,null);
        }
    }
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
        t.setBackground(shape(primary ? ORANGE : PANEL, 6));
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
        e.setBackground(shape(PANEL, 6));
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
        v.setOnApplyWindowInsetsListener((view, i) -> {
            view.setPadding(i.getSystemWindowInsetLeft(), i.getSystemWindowInsetTop(),
                i.getSystemWindowInsetRight(), i.getSystemWindowInsetBottom());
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
        top.setPadding(dp(15),0,dp(3),0);
        choose = text("",22,WHITE,true);
        choose.setSingleLine(true);
        choose.setEllipsize(TextUtils.TruncateAt.END);
        choose.setCompoundDrawables(null, null, glyph(Glyph.DOWN,WHITE,20),null);
        choose.setCompoundDrawablePadding(dp(7));
        choose.setOnClickListener(v -> picker());
        FrameLayout choice = new FrameLayout(this);
        choice.addView(choose,-2,-1);
        top.addView(choice, new LinearLayout.LayoutParams(0,-1,1f));
        top.addView(tool(Glyph.SEARCH,"Поиск",() -> {
            if (query.getVisibility()==View.VISIBLE) closeSearch();
            else {
                query.setVisibility(View.VISIBLE);
                query.requestFocus();
                query.post(() -> getSystemService(InputMethodManager.class).showSoftInput(query,0));
            }
        }),dp(48),dp(48));
        top.addView(tool(Glyph.ADJUST,"Сортировка и обновление",this::settings),dp(48),dp(48));
        content.addView(top,-1,dp(56));
        query = input("Поиск в подборке");
        query.setOnEditorActionListener((field, action, event) -> {
            if (action != EditorInfo.IME_ACTION_DONE) return false;
            hideKeyboard();
            return true;
        });
        changed(query, this::filter);
        query.setVisibility(View.GONE);
        content.addView(query, -1, dp(46));
        status = text("", 14, MUTED, false);
        status.setGravity(Gravity.CENTER);
        status.setPadding(dp(18),dp(14),dp(18),dp(14));
        content.addView(status, -1, -2);
        grid = new GridView(this);
        int width = getResources().getConfiguration().screenWidthDp;
        grid.setNumColumns(Math.max(3,Math.min(8,width/145)));
        grid.setHorizontalSpacing(dp(2));
        grid.setVerticalSpacing(dp(2));
        grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);
        grid.setSelector(new ColorDrawable(Color.TRANSPARENT));
        grid.setAdapter(adapter);
        grid.setOnItemClickListener((parent,view,pos,id) -> {
            if (pos >= 0 && pos < visible.size()) new Viewer(pos);
        });
        grid.setOnItemLongClickListener((parent,view,pos,id) -> {
            Photo p = visible.get(pos);
            toggle(p);
            toast(likes.containsKey(p.path) ? "Добавлено в избранное" : "Удалено из избранного");
            return true;
        });
        content.addView(grid,new LinearLayout.LayoutParams(-1,0,1));
        LinearLayout nav = line(false);
        String[] names={"Обои","Подборки","Избранное"};
        for (int i=0;i<3;i++) {
            TextView item=tabs[i]=text(names[i],12,WHITE,false);
            item.setGravity(Gravity.CENTER);
            item.setPadding(0,dp(9),0,dp(7));
            item.setCompoundDrawablePadding(dp(3));
            item.setFocusable(true);
            nav.addView(item,new LinearLayout.LayoutParams(0,-1,1));
        }
        tabs[0].setOnClickListener(v -> { saved=false; collection=""; openCollection(); });
        tabs[1].setOnClickListener(v -> picker());
        tabs[2].setOnClickListener(v -> { saved=true; openCollection(); });
        content.addView(nav,-1,dp(60));
        content.setFocusableInTouchMode(true);
        content.requestFocus();
        setContentView(content);
        if (state != null) {
            saved = state.getBoolean("saved");
            sort = state.getInt("sort");
            selected = state.getString("selected","");
            collection = state.getString("collection", "");
        }
        openCollection();
        if (state != null && !state.getString("q","").isEmpty()) {
            query.setVisibility(View.VISIBLE);
            query.setText(state.getString("q",""));
        }
        reload(false);
    }
    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putString("collection", collection);
        out.putBoolean("saved", saved);
        out.putInt("sort", sort);
        out.putString("selected", selected);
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
    private void closeSearch() {
        hideKeyboard();
        query.setText("");
        query.setVisibility(View.GONE);
    }
    private void settings() {
        hideKeyboard();
        new AlertDialog.Builder(this).setTitle("Сортировка")
            .setSingleChoiceItems(order,sort,(dialog,i) -> {
                sort=i; filter(); dialog.dismiss();
            }).setNeutralButton("Обновить каталог",(dialog,i) -> reload(true))
            .setNegativeButton("Закрыть",null).show();
    }
    private void reload(boolean manual) { reload(manual,0); }
    private void reload(boolean manual, int attempt) {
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
                ui(() -> {
                    if (manual) toast(error(ex));
                    else if (attempt<3 && Catalog.temporary(ex)) {
                        grid.postDelayed(() -> {
                            if (alive()) reload(false,attempt+1);
                        }, 1800L << attempt);
                    }
                    // The bundled collection list still works without an API request.
                });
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
        choose.setText(saved ? "Избранное" : dir.isEmpty() ? "Все обои" : dir.replace("--"," / "));
        tabs();
        closeSearch();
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
        String label = note;
        if (label.isEmpty()) {
            if (saved && likes.isEmpty()) label="В избранном пока пусто. Откройте обои и нажмите на сердце.";
            else if (visible.isEmpty()) label="Нет совпадений. Попробуйте другую подборку.";
            else if (!saved && partial.contains(folders.get(collection))) label="Показана часть коллекции";
        }
        status.setText(label);
        status.setVisibility(label.isEmpty() ? View.GONE : View.VISIBLE);
    }
    private void filter() {
        String q = query.getText().toString().trim().toLowerCase(Locale.ROOT);
        visible.clear();
        Collection<Photo> source = saved ? likes.values() : active;
        for (Photo p : source) if (q.isEmpty() || p.path.toLowerCase(Locale.ROOT).contains(q) ||
                p.title.toLowerCase(Locale.ROOT).contains(q)) visible.add(p);
        switch (sort) {
            case 1: visible.sort((a,b) -> a.title.compareToIgnoreCase(b.title)); break;
            case 2: visible.sort((a,b) -> Long.compare(a.bytes,b.bytes)); break;
            case 3: visible.sort((a,b) -> Long.compare(b.bytes,a.bytes)); break;
        }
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
        final FrameLayout box = new FrameLayout(MainActivity.this);
        final ImageView image = new ImageView(MainActivity.this);
        final TextView place = text("", 12, MUTED, false);
        Future<?> task;
        int generation;
        Card(boolean mini) {
            box.setBackgroundColor(PANEL);
            place.setGravity(Gravity.CENTER);
            place.setMaxLines(2);
            place.setTextSize(mini ? 9 : 12);
            box.addView(place,-1,-1);
            image.setScaleType(ImageView.ScaleType.CENTER_CROP);
            box.addView(image,-1,-1);
            box.setTag(this);
            if (!mini) {
                int w=grid.getColumnWidth();
                int h=Math.max(dp(90),Math.round(w*1.29f));
                if (grid.getNumColumns()==3 && grid.getHeight()>w*4) {
                    // Fit four rows on a phone and avoid a clipped bottom row.
                    h=Math.min(h,(grid.getHeight()-3*grid.getVerticalSpacing())/4);
                }
                box.setLayoutParams(new AbsListView.LayoutParams(-1,h));
            }
        }
        void bind(Photo p) {
            ++generation;
            box.setContentDescription("Открыть " + p.title);
            GradientDrawable border = shape(Color.TRANSPARENT,0);
            if (p.path.equals(selected)) border.setStroke(dp(2),ORANGE);
            box.setForeground(border);
            if (task != null) task.cancel(true);
            Bitmap cached = small.get(p.path);
            image.setImageBitmap(cached);
            place.setText("");
            if (cached != null) return;
            if (p.bytes > 3L * Catalog.MB) {
                place.setText("Открыть\n" + p.size());
                return;
            }
            box.setContentDescription("Загрузка · " + p.title);
            place.setText("Загрузка…");
            requestThumbnail(p,generation,0);
        }
        void requestThumbnail(Photo p,int ticket,int attempt) {
            if (ticket!=generation || !alive()) return;
            Bitmap known=small.get(p.path);
            if (known!=null) {
                box.setContentDescription("Открыть " + p.title);
                image.setImageBitmap(known);
                place.setText("");
                return;
            }
            task = thumbs.submit(() -> {
                try {
                    Bitmap thumb=Catalog.image(getCacheDir(),p,true);
                    small.put(p.path,thumb);
                    ui(() -> {
                        if (ticket==generation) {
                            box.setContentDescription("Открыть " + p.title);
                            image.setImageBitmap(thumb);
                            place.setText("");
                        }
                    });
                } catch (Exception ex) {
                    if (Thread.currentThread().isInterrupted()) return;
                    ui(() -> {
                        if (ticket!=generation) return;
                        if (attempt==0) android.util.Log.i("AllWallpeper","Thumbnail unavailable: "+ex.getClass().getSimpleName());
                        if (attempt<4 && Catalog.temporary(ex)) {
                            // No added network permissions. Stop as soon as the cell
                            // is recycled, the screen closes or a download succeeds.
                            box.postDelayed(() -> {
                                if (box.isAttachedToWindow() && ticket==generation)
                                    requestThumbnail(p,ticket,attempt+1);
                            }, 1100L << attempt);
                        } else {
                            box.setContentDescription("Без миниатюры · " + p.title);
                            place.setText("Открыть фото");
                        }
                    });
                }
            });
        }
    }
    private final class Cards extends BaseAdapter {
        @Override public int getCount() { return visible.size(); }
        @Override public Photo getItem(int pos) { return visible.get(pos); }
        @Override public long getItemId(int pos) { return pos; }
        @Override public View getView(int pos, View recycled, ViewGroup parent) {
            Card card = recycled == null ? new Card(false) : (Card)recycled.getTag();
            card.bind(getItem(pos));
            return card.box;
        }
    }

    // The displayed list is a snapshot. Removing a favourite must not shift
    // which image (or which crop) is applied while this viewer is on screen.
    private final class Viewer {
        final List<Photo> photos = new ArrayList<>(visible);
        final Dialog dialog = new Dialog(MainActivity.this, android.R.style.Theme_Material_NoActionBar);
        final LinearLayout strip = line(false), actions = line(false), head = line(false);
        final TextView counter = text("",14,WHITE,false);
        final TextView details = text("",13,WHITE,false);
        final TextView apply = button("Установить",true);
        final TextView like, crop;
        final CropView big;
        final Card[] frames = new Card[Math.min(photos.size(),7)];
        int index, serial;
        boolean editing, applying;
        Future<?> request;

        Viewer(int initial) {
            hideKeyboard();
            LinearLayout wrap = line(true);
            insets(wrap);
            FrameLayout canvas = new FrameLayout(MainActivity.this);
            big = new CropView(MainActivity.this, delta -> show(index+delta));
            canvas.addView(big,-1,-1);
            head.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{0x9c000000,0x00000000}));
            head.addView(tool(Glyph.BACK,"Назад",dialog::dismiss),dp(48),dp(48));
            head.addView(new Space(MainActivity.this),new LinearLayout.LayoutParams(0,-1,1));
            like = tool(Glyph.HEART,"В избранное",() -> {
                toggle(photos.get(index));
                updateHeart();
            });
            head.addView(like,dp(48),dp(48));
            canvas.addView(head,-1,dp(54));
            details.setGravity(Gravity.CENTER);
            details.setPadding(dp(12),dp(7),dp(12),dp(7));
            details.setBackground(shape(0xca111111,6));
            details.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
            canvas.addView(details,new FrameLayout.LayoutParams(-2,-2,Gravity.CENTER));
            wrap.addView(canvas,new LinearLayout.LayoutParams(-1,0,1));
            strip.setGravity(Gravity.CENTER);
            strip.setPadding(0,dp(12),0,dp(6));
            for (int i=0;i<frames.length;i++) {
                Card card = frames[i] = new Card(true);
                LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,-1,1);
                lp.setMargins(dp(1),0,dp(1),0);
                strip.addView(card.box,lp);
            }
            wrap.addView(strip,-1,dp(76));
            actions.setPadding(dp(12),dp(6),dp(12),dp(8));
            counter.setSingleLine(true);
            counter.setTypeface(Typeface.MONOSPACE);
            counter.setOnClickListener(v -> {
                Photo p=photos.get(index);
                if (editing) big.reset();
                else new AlertDialog.Builder(MainActivity.this).setTitle(p.title)
                    .setMessage(p.source()+"\n"+p.size()).setPositiveButton("Закрыть",null).show();
            });
            actions.addView(counter,new LinearLayout.LayoutParams(0,dp(48),1));
            crop = tool(Glyph.CROP,"Кадрировать",() -> edit(true));
            actions.addView(crop,dp(48),dp(48));
            LinearLayout end = line(false);
            end.setGravity(Gravity.END|Gravity.CENTER_VERTICAL);
            apply.setMinWidth(dp(116));
            end.addView(apply,-2,dp(46));
            actions.addView(end,new LinearLayout.LayoutParams(0,-2,1));
            wrap.addView(actions,-1,-2);
            dialog.setContentView(wrap);
            dialog.setOnDismissListener(v -> {
                if (request!=null) request.cancel(true);
                for (Card frame:frames) if (frame.task!=null) frame.task.cancel(true);
                big.photo(null);
                if (alive()) {
                    adapter.notifyDataSetChanged();
                    int pos=visible.indexOf(photos.get(index));
                    if (pos>=0 && (pos<grid.getFirstVisiblePosition() || pos>grid.getLastVisiblePosition()))
                        grid.setSelection(pos);
                }
            });
            dialog.show();
            show(initial);
        }
        void updateHeart() {
            boolean liked=likes.containsKey(photos.get(index).path);
            like.setContentDescription(liked ? "Убрать из избранного" : "В избранное");
            like.setCompoundDrawables(null,glyph(liked ? Glyph.LIKED : Glyph.HEART,liked ? ORANGE : WHITE,23),null,null);
        }
        void edit(boolean enabled) {
            editing=enabled;
            big.edit(enabled);
            head.setVisibility(enabled ? View.GONE : View.VISIBLE);
            strip.setVisibility(enabled ? View.GONE : View.VISIBLE);
            crop.setVisibility(enabled ? View.INVISIBLE : View.VISIBLE);
            counter.setText(enabled ? "Сбросить" : String.format(Locale.ROOT,"%02d / %02d",index+1,photos.size()));
            counter.setContentDescription(enabled ? "Сбросить" : "Об изображении");
            apply.setText(enabled ? "Готово" : "Установить");
            apply.setContentDescription(enabled ? "Готово" : "Установить обои");
            if (enabled) toast("Перемещайте фото и меняйте масштаб двумя пальцами");
        }
        void show(int next) {
            if (applying || editing || next<0 || next>=photos.size()) return;
            if (request!=null) request.cancel(true);
            int generation=++serial;
            index=next;
            Photo photo=photos.get(index);
            selected=photo.path;
            updateHeart();
            edit(false);
            int start=Math.max(0,Math.min(photos.size()-frames.length,index-frames.length/2));
            for (int i=0;i<frames.length;i++) {
                final int pos=start+i;
                Card frame=frames[i];
                frame.bind(photos.get(pos));
                frame.box.setSelected(pos==index);
                frame.box.setOnClickListener(v -> { if (pos!=index) show(pos); });
            }
            big.photo(small.get(photo.path));
            apply.setOnClickListener(null);
            apply.setEnabled(false); apply.setAlpha(.5f);
            crop.setEnabled(false); crop.setAlpha(.5f);
            details.setVisibility(View.VISIBLE);
            details.setText("Загрузка · "+photo.size());
            request=full.submit(() -> {
                try {
                    Bitmap b=Catalog.image(getCacheDir(),photo,false);
                    ui(() -> {
                        if (!dialog.isShowing() || serial!=generation) return;
                        big.photo(b);
                        details.setVisibility(View.GONE);
                        apply.setEnabled(true); apply.setAlpha(1);
                        crop.setEnabled(true); crop.setAlpha(1);
                        apply.setOnClickListener(v -> {
                            if (editing) edit(false);
                            else destination(this,b,big.crop());
                        });
                    });
                } catch (Exception ex) {
                    ui(() -> {
                        if (!dialog.isShowing() || serial!=generation) return;
                        details.setText(error(ex));
                        apply.setText("Повторить");
                        apply.setContentDescription("Попробовать снова");
                        apply.setEnabled(true); apply.setAlpha(1);
                        apply.setOnClickListener(v -> show(index));
                    });
                }
            });
        }
    }
    private void destination(Viewer preview, Bitmap b, Rect crop) {
        String[] options = {"Главный экран", "Экран блокировки", "Оба экрана"};
        int[] flags = {WallpaperManager.FLAG_SYSTEM, WallpaperManager.FLAG_LOCK,
            WallpaperManager.FLAG_SYSTEM | WallpaperManager.FLAG_LOCK};
        new AlertDialog.Builder(this).setTitle("Куда установить обои?").setItems(options, (d,i) ->
            new AlertDialog.Builder(this).setTitle("Заменить обои?")
                .setMessage(options[i] + ". Будет установлен выбранный фрагмент изображения.")
                .setNegativeButton("Отмена", null)
                .setPositiveButton("Установить", (v,n) -> applyWallpaper(preview,b,crop,flags[i]))
                .show()
        ).setNegativeButton("Отмена", null).show();
    }
    private void applyWallpaper(Viewer preview, Bitmap b, Rect crop, int flags) {
        WallpaperManager service = WallpaperManager.getInstance(this);
        if (!service.isWallpaperSupported() || !service.isSetWallpaperAllowed()) {
            toast("Система запрещает смену обоев."); return;
        }
        Dialog dialog=preview.dialog;
        TextView apply=preview.apply;
        preview.applying=true;
        preview.crop.setEnabled(false);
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
                ui(() -> { dialog.dismiss(); toast("Обои установлены"); });
            } catch (IOException | RuntimeException | OutOfMemoryError ex) {
                ui(() -> {
                    String msg = "Не удалось установить обои. Проверьте разрешения и настройки устройства.";
                    toast(msg);
                    preview.applying=false;
                    preview.crop.setEnabled(true);
                    apply.setEnabled(true);
                    apply.setText("Установить");
                });
            }
        });
    }
}
