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
    private static final int BG = 0xff10151c, PANEL = 0xff252c34, WHITE = 0xfff6f9fc;
    private static final int MUTED = 0xffb3c0ce, CYAN = 0xff69c8fa, INK = 0xff071722;
    private final Map<String, String> folders = new TreeMap<>();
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
    private final Map<String,Photo> history = new LinkedHashMap<>();
    private final Map<String,Map<String,Photo>> playlists = new LinkedHashMap<>();
    private String playlist = "";
    private int page = 1, format, refreshId;
    private final String[] formats = {"All images", "JPEG", "PNG", "WebP", "Under 1 MB"};
    private TextView filters, sorting, lists;
    private Future<?> directoryTask;
    private int revision;
    private GridView grid;
    private EditText query;
    private TextView choose, status;
    private final TextView[] tabs = new TextView[3];
    private final String[] order = {"Default", "Name", "Smallest", "Largest"};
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
        int current = page;
        int[] icons = {Glyph.PERSON, Glyph.GRID, Glyph.HEART};
        for (int i=0;i<tabs.length;i++) {
            int color = i==current ? CYAN : WHITE;
            tabs[i].setSelected(i==current);
            tabs[i].setTextColor(color);
            tabs[i].setCompoundDrawables(null,glyph(icons[i],color,21),null,null);
            tabs[i].setBackground(shape(i==current ? 0xff263e52 : Color.TRANSPARENT, 18));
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
        GradientDrawable bg = shape(primary ? CYAN : PANEL, 11);
        if (!primary) bg.setStroke(dp(1), 0xff47515c);
        t.setBackground(new RippleDrawable(android.content.res.ColorStateList.valueOf(0x29ffffff), bg, null));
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
        GradientDrawable bg = shape(0xff20272f, 11);
        bg.setStroke(dp(1), 0xff404c57);
        e.setBackground(bg);
        e.setCompoundDrawables(glyph(Glyph.SEARCH, WHITE, 18), null, null, null);
        e.setCompoundDrawablePadding(dp(10));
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
        if (ex instanceof SecurityException) return "Wallpaper changes are disabled on this device.";
        return "Check your connection and try again.";
    }
    private void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_LONG).show(); }
    private void readPhotos(JSONArray items, Map<String,Photo> result) throws JSONException {
        for (int i = 0; i < items.length(); i++) {
            Photo p = Photo.from(items.getJSONArray(i));
            // Reuse translated titles for favorites saved by earlier releases.
            for (Photo pick : picks) if (pick.path.equals(p.path)) { p = pick; break; }
            result.put(p.path, p);
        }
    }
    private JSONArray encode(Map<String,Photo> photos) {
        JSONArray array = new JSONArray();
        for (Photo photo : photos.values()) array.put(photo.json());
        return array;
    }
    private void readCatalog() {
        try (InputStream stream = getAssets().open("catalog.json")) {
            Catalog.Listing library = Catalog.read(stream);
            folders.putAll(library.folders);
            picks.addAll(library.photos);
        } catch (IOException | JSONException ex) { toast("Fetching the library from GitHub…"); }
        SharedPreferences prefs = getPreferences(MODE_PRIVATE);
        try {
            readPhotos(new JSONArray(prefs.getString("favorites","[]")),likes);
            readPhotos(new JSONArray(prefs.getString("history","[]")),history);
            JSONArray groups = new JSONArray(prefs.getString("playlists","[]"));
            for (int i=0;i<groups.length();i++) {
                JSONArray group=groups.getJSONArray(i);
                Map<String,Photo> photos = new LinkedHashMap<>();
                readPhotos(group.getJSONArray(1),photos);
                playlists.put(group.getString(0),photos);
            }
        } catch (JSONException ex) { toast("Some saved items could not be read."); }
        try {
            if (HttpResponseCache.getInstalled() == null)
                HttpResponseCache.install(new File(getCacheDir(), "network"), 80L * Catalog.MB);
        } catch (IOException ignored) { /* A disk cache is optional. */ }
    }
    private void saveLists() {
        JSONArray entries=new JSONArray();
        for (String name : playlists.keySet())
            entries.put(new JSONArray().put(name).put(encode(playlists.get(name))));
        getPreferences(MODE_PRIVATE).edit().putString("playlists",entries.toString()).apply();
        if (page==1 && !playlist.isEmpty()) filter();
    }
    private TextView chip(LinearLayout row,String label,int icon,Runnable action) {
        TextView item=button(label,false);
        item.setTextSize(13);
        item.setMinHeight(0);
        item.setPadding(dp(9),0,dp(9),0);
        item.setCompoundDrawablePadding(dp(4));
        if (icon==Glyph.DOWN) item.setCompoundDrawables(null,null,glyph(icon,WHITE,15),null);
        else item.setCompoundDrawables(glyph(icon,WHITE,16),null,null,null);
        item.setOnClickListener(v -> action.run());
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(38),1);
        lp.setMargins(dp(3),0,dp(3),0);
        row.addView(item,lp);
        return item;
    }
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        readCatalog();
        LinearLayout content = line(true);
        insets(content);
        content.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
            new int[]{0xff191f27,BG,0xff0c1118}));
        LinearLayout top = line(false);
        top.setPadding(dp(17),0,dp(4),0);
        choose = text("",24,WHITE,true);
        choose.setSingleLine(true);
        choose.setEllipsize(TextUtils.TruncateAt.END);
        choose.setOnClickListener(v -> picker());
        top.addView(choose, new LinearLayout.LayoutParams(0,-1,1f));
        top.addView(tool(Glyph.FOLDER,"Collections",this::picker),dp(48),dp(48));
        top.addView(tool(Glyph.REFRESH,"Refresh library",() -> reload(true)),dp(48),dp(48));
        content.addView(top,-1,dp(56));
        query = input("Search by name or path");
        query.setOnEditorActionListener((field, action, event) -> {
            if (action != EditorInfo.IME_ACTION_DONE) return false;
            hideKeyboard();
            return true;
        });
        changed(query, this::filter);
        LinearLayout.LayoutParams search = new LinearLayout.LayoutParams(-1,dp(44));
        search.setMargins(dp(12),0,dp(12),0);
        content.addView(query,search);
        LinearLayout controls = line(false);
        controls.setPadding(dp(9),dp(9),dp(9),dp(13));
        filters=chip(controls,"Filters",Glyph.ADJUST,() -> {
            hideKeyboard();
            new AlertDialog.Builder(this).setTitle("Filter wallpapers")
                .setSingleChoiceItems(formats,format,(d,i) -> { format=i; d.dismiss(); filter(); })
                .setNegativeButton("Cancel",null).show();
        });
        lists=chip(controls,"Playlists",Glyph.LIST,() -> playlistPicker(null));
        sorting=chip(controls,order[0],Glyph.DOWN,() -> {
            hideKeyboard();
            new AlertDialog.Builder(this).setTitle("Sort by")
                .setSingleChoiceItems(order,sort,(d,i) -> { sort=i; d.dismiss(); filter(); })
                .setNegativeButton("Cancel",null).show();
        });
        content.addView(controls,-1,-2);
        status = text("", 14, MUTED, false);
        status.setGravity(Gravity.CENTER);
        status.setPadding(dp(18),dp(14),dp(18),dp(14));
        content.addView(status, -1, -2);
        grid = new GridView(this);
        int width = getResources().getConfiguration().screenWidthDp;
        grid.setNumColumns(Math.max(2,Math.min(8,width/195)));
        grid.setPadding(dp(10),0,dp(10),dp(7));
        grid.setHorizontalSpacing(dp(8));
        grid.setVerticalSpacing(dp(8));
        grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);
        grid.setSelector(new ColorDrawable(Color.TRANSPARENT));
        grid.setAdapter(adapter);
        content.addView(grid,new LinearLayout.LayoutParams(-1,0,1));
        LinearLayout nav = line(false);
        nav.setPadding(dp(10),dp(5),dp(10),dp(5));
        nav.setBackgroundColor(0xff171e26);
        String[] names={"Mine","Explore","Favorites"};
        for (int i=0;i<3;i++) {
            TextView item=tabs[i]=text(names[i],12,WHITE,true);
            item.setGravity(Gravity.CENTER);
            item.setPadding(0,dp(6),0,dp(5));
            item.setCompoundDrawablePadding(dp(2));
            item.setFocusable(true);
            int destination = i;
            item.setOnClickListener(v -> {
                page=destination;
                if (page==1) { collection=""; playlist=""; }
                openCollection();
            });
            nav.addView(item,new LinearLayout.LayoutParams(0,-1,1));
        }
        content.addView(nav,-1,dp(64));
        content.setFocusableInTouchMode(true);
        content.requestFocus();
        setContentView(content);
        if (state != null) {
            page = state.getInt("page",1);
            sort = state.getInt("sort");
            format = state.getInt("format");
            playlist = state.getString("playlist","");
            selected = state.getString("selected","");
            collection = state.getString("collection", "");
        }
        openCollection();
        if (state != null) query.setText(state.getString("q",""));
        reload(false);
    }
    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putString("collection", collection);
        out.putInt("page", page);
        out.putInt("sort", sort);
        out.putInt("format", format);
        out.putString("playlist",playlist);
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
    private void reload(boolean manual) {
        int generation=++refreshId;
        if (manual) toast("Refreshing library…");
        directory.submit(() -> {
            try {
                Catalog.Listing result;
                try {
                    result = Catalog.latest();
                } catch (Exception ex) {
                    // Missing index or a first run before the indexing workflow finishes.
                    result = Catalog.list("", "");
                    if (result.partial) throw new IOException("GitHub returned an incomplete directory.");
                    Catalog.Listing base;
                    try (InputStream stream = getAssets().open("catalog.json")) { base=Catalog.read(stream); }
                    int insert=0;
                    for (Photo p : base.photos)
                        if (p.path.contains("/") && result.folders.containsKey(p.path.split("/",2)[0]))
                            result.photos.add(insert++,p);
                }
                Catalog.Listing library=result;
                ui(() -> {
                    if (generation!=refreshId) return;
                    String previous=folders.get(collection);
                    folders.clear();
                    folders.putAll(library.folders);
                    picks.clear();
                    picks.addAll(library.photos);
                    if (manual) {
                        listings.clear();
                        partial.clear();
                        small.evictAll();
                    }
                    if (page==1 && playlist.isEmpty()) {
                        if (!collection.isEmpty() && (manual || !Objects.equals(previous,folders.get(collection)))) {
                            if (!folders.containsKey(collection)) collection="";
                            String q=query.getText().toString();
                            openCollection();
                            if (!q.isEmpty()) query.setText(q);
                        } else if (collection.isEmpty()) filter();
                    }
                });
            } catch (Exception ex) {
                ui(() -> { if (manual && generation==refreshId) toast(error(ex)); });
            }
        });
    }
    private void picker() {
        hideKeyboard();
        List<String> names = new ArrayList<>();
        names.add("Library · Featured");
        for (String dir : folders.keySet()) names.add(dir.replace("--", " / "));
        ArrayAdapter<String> choices = new ArrayAdapter<>(this, android.R.layout.simple_list_item_1, names);
        LinearLayout panel = line(true);
        panel.setPadding(dp(12),dp(10),dp(12),0);
        EditText search = input("Find a collection");
        changed(search, () -> choices.getFilter().filter(search.getText()));
        ListView rows = new ListView(this);
        rows.setAdapter(choices);
        panel.addView(search, -1, dp(48));
        panel.addView(rows, -1, -2);
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle("Collections · " + folders.size())
            .setView(panel).setNegativeButton("Cancel", null).create();
        rows.setOnItemClickListener((a, v, pos, id) -> {
            String name = choices.getItem(pos);
            collection = name.equals("Library · Featured") ? "" : name.replace(" / ", "--");
            page=1;
            playlist="";
            dialog.dismiss();
            openCollection();
        });
        dialog.show();
    }
    private void openList(String name) {
        playlist=name; collection=""; page=1; openCollection();
    }
    private void playlistPicker(Photo photo) {
        hideKeyboard();
        List<String> names=new ArrayList<>(playlists.keySet());
        String[] labels=new String[names.size()];
        for (int i=0;i<names.size();i++) {
            Map<String,Photo> group=playlists.get(names.get(i));
            labels[i]=(photo!=null && group.containsKey(photo.path) ? "Remove from " : "") +
                names.get(i)+"  ·  "+group.size();
        }
        AlertDialog.Builder picker=new AlertDialog.Builder(this)
            .setTitle(photo==null ? "Playlists" : "Add to playlist")
            .setNegativeButton("Close",null)
            .setPositiveButton("New playlist",(d,i) -> {
                EditText name = new EditText(this);
                name.setHint("Playlist name");
                name.setSingleLine();
                name.setFilters(new InputFilter[]{new InputFilter.LengthFilter(48)});
                new AlertDialog.Builder(this).setTitle("New playlist").setView(name)
                    .setNegativeButton("Cancel",null).setPositiveButton("Create",(v,n) -> {
                        String title=name.getText().toString().trim();
                        if (title.isEmpty() || playlists.containsKey(title)) { toast("Choose a unique name."); return; }
                        Map<String,Photo> group=new LinkedHashMap<>();
                        if (photo!=null) group.put(photo.path,photo);
                        playlists.put(title,group);
                        saveLists();
                        if (photo==null) openList(title);
                        else toast("Added to "+title);
                    }).show();
            });
        if (names.isEmpty()) picker.setMessage("Create a playlist, then add wallpapers from the preview.");
        else picker.setItems(labels,(d,i) -> {
            String name=names.get(i);
            if (photo==null) { openList(name); return; }
            Map<String,Photo> group=playlists.get(name);
            if (group.remove(photo.path)==null) { group.put(photo.path,photo); toast("Added to "+name); }
            else toast("Removed from "+name);
            saveLists();
        });
        if (photo==null && page==1 && !playlist.isEmpty())
            picker.setNeutralButton("Delete",(d,i) -> new AlertDialog.Builder(this)
                .setTitle("Delete "+playlist+"?").setNegativeButton("Cancel",null)
                .setPositiveButton("Delete",(v,n) -> {
                    playlists.remove(playlist); playlist=""; saveLists(); openList("");
                }).show());
        picker.show();
    }
    private void openCollection() {
        if (directoryTask != null) directoryTask.cancel(true);
        final int id = ++revision;
        final String dir = collection, sha = folders.get(dir), key=dir+"/"+sha;
        hideKeyboard();
        choose.setText(page==2 ? "Favorites" : page==0 ? "Mine" : !playlist.isEmpty() ? playlist :
            dir.isEmpty() ? "Library" : dir.replace("--"," / "));
        tabs();
        if (query.length()>0) query.setText("");
        note = "";
        if (page!=1 || dir.isEmpty()) {
            active = picks;
        } else if (sha == null) {
            active = Collections.emptyList();
            note = "Collection unavailable. Refresh the library.";
        } else if (listings.containsKey(key)) {
            active = listings.get(key);
        } else {
            active = Collections.emptyList();
            note = "Loading collection…";
            directoryTask = directory.submit(() -> {
                try {
                    Catalog.Listing result = Catalog.list(dir, sha);
                    ui(() -> {
                        if (id != revision) return;
                        listings.put(key, result.photos);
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
            if (page==2 && likes.isEmpty()) label="Tap the star on a wallpaper to add a favorite.";
            else if (page==0 && history.isEmpty()) label="Wallpapers you set will appear here.";
            else if (page==1 && !playlist.isEmpty() && playlists.get(playlist).isEmpty())
                label="Open a wallpaper and use Playlists to add it here.";
            else if (visible.isEmpty()) label="No matches. Try a different filter or collection.";
            else if (page==1 && partial.contains(folders.get(collection))) label="Showing a partial collection";
        }
        status.setText(label);
        status.setVisibility(label.isEmpty() ? View.GONE : View.VISIBLE);
    }
    private void filter() {
        String q = query.getText().toString().trim().toLowerCase(Locale.ROOT);
        visible.clear();
        Collection<Photo> source = page==0 ? history.values() : page==2 ? likes.values() :
            playlist.isEmpty() ? active : playlists.get(playlist).values();
        for (Photo p : source) {
            String name=p.path.toLowerCase(Locale.ROOT);
            if (!q.isEmpty() && !name.contains(q) && !p.title.toLowerCase(Locale.ROOT).contains(q)) continue;
            if (format==1 && !name.endsWith(".jpg") && !name.endsWith(".jpeg")) continue;
            if (format==2 && !name.endsWith(".png")) continue;
            if (format==3 && !name.endsWith(".webp")) continue;
            if (format==4 && p.bytes>=Catalog.MB) continue;
            visible.add(p);
        }
        if (page==0) Collections.reverse(visible);
        switch (sort) {
            case 1: visible.sort((a,b) -> a.title.compareToIgnoreCase(b.title)); break;
            case 2: visible.sort((a,b) -> Long.compare(a.bytes,b.bytes)); break;
            case 3: visible.sort((a,b) -> Long.compare(b.bytes,a.bytes)); break;
        }
        sorting.setText(order[sort]);
        filters.setText(format==0 ? "Filters" : formats[format]);
        filters.setTextColor(format==0 ? WHITE : CYAN);
        lists.setTextColor(page==1 && !playlist.isEmpty() ? CYAN : WHITE);
        adapter.notifyDataSetChanged();
        grid.setSelection(0);
        updateStatus();
    }
    private void toggle(Photo p) {
        if (likes.containsKey(p.path)) likes.remove(p.path);
        else likes.put(p.path, p);
        getPreferences(MODE_PRIVATE).edit().putString("favorites",encode(likes).toString()).apply();
        if (page==2) filter();
        else adapter.notifyDataSetChanged();
    }

    private final class Card {
        final FrameLayout box = new FrameLayout(MainActivity.this);
        final ImageView image = new ImageView(MainActivity.this);
        final TextView place = text("", 12, MUTED, false);
        final TextView title = text("", 13, WHITE, true);
        final TextView star = text("",0,WHITE,false);
        Future<?> task;
        int generation;
        Card() {
            box.setBackground(shape(PANEL,11));
            box.setClipToOutline(true);
            place.setGravity(Gravity.CENTER);
            place.setMaxLines(2);
            box.addView(place,-1,-1);
            image.setScaleType(ImageView.ScaleType.CENTER_CROP);
            box.addView(image,-1,-1);
            title.setSingleLine(true);
            title.setEllipsize(TextUtils.TruncateAt.END);
            title.setPadding(dp(10),0,dp(8),dp(9));
            title.setGravity(Gravity.BOTTOM);
            title.setShadowLayer(dp(3),0,1,Color.BLACK);
            title.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{0x00000000,0x6e000611,0xd9080d14}));
            box.addView(title,new FrameLayout.LayoutParams(-1,dp(49),Gravity.BOTTOM));
            star.setPadding(dp(12),dp(10),dp(10),dp(12));
            star.setBackground(new GradientDrawable(GradientDrawable.Orientation.TR_BL,
                new int[]{0xa2000000,0x30000000,0x00000000}));
            box.addView(star,new FrameLayout.LayoutParams(dp(42),dp(42),Gravity.TOP|Gravity.END));
            box.setTag(this);
            box.setLayoutParams(new AbsListView.LayoutParams(-1, Math.max(dp(98),Math.round(grid.getColumnWidth()*.62f))));
        }
        void bind(Photo p,int pos) {
            ++generation;
            title.setText(p.title);
            boolean liked=likes.containsKey(p.path);
            star.setContentDescription((liked ? "Remove favorite " : "Favorite ")+p.title);
            star.setCompoundDrawables(null,glyph(liked ? Glyph.STARRED : Glyph.STAR,liked ? CYAN : WHITE,19),null,null);
            star.setOnClickListener(v -> toggle(p));
            box.setOnClickListener(v -> {
                if (pos<visible.size() && visible.get(pos)==p) new Viewer(pos);
            });
            box.setOnLongClickListener(v -> { playlistPicker(p); return true; });
            box.setContentDescription("Open " + p.title);
            GradientDrawable border = shape(Color.TRANSPARENT,11);
            border.setStroke(dp(p.path.equals(selected) ? 3 : 1),p.path.equals(selected) ? CYAN : 0x37455462);
            box.setForeground(border);
            if (task != null) task.cancel(true);
            Bitmap cached = small.get(p.path);
            image.setImageBitmap(cached);
            place.setText("");
            if (cached != null) return;
            if (p.bytes > 3L * Catalog.MB) {
                place.setText("Open · " + p.size());
                return;
            }
            box.setContentDescription("Loading · " + p.title);
            place.setText("Loading…");
            requestThumbnail(p,generation,0);
        }
        void requestThumbnail(Photo p,int ticket,int attempt) {
            if (ticket!=generation || !alive()) return;
            Bitmap known=small.get(p.path);
            if (known!=null) {
                box.setContentDescription("Open " + p.title);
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
                            box.setContentDescription("Open " + p.title);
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
                            box.setContentDescription("No thumbnail · " + p.title);
                            place.setText("Tap to load");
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
            Card card = recycled == null ? new Card() : (Card)recycled.getTag();
            card.bind(getItem(pos),pos);
            return card.box;
        }
    }

    // The displayed list is a snapshot. Removing a favourite must not shift
    // which image (or which crop) is applied while this viewer is on screen.
    private final class Viewer {
        final List<Photo> photos = new ArrayList<>(visible);
        final Dialog dialog = new Dialog(MainActivity.this, android.R.style.Theme_Material_NoActionBar);
        final LinearLayout head = line(false), sheet=line(true), editor=line(false), clock=line(true);
        final ScrollView sheetScroll = new ScrollView(MainActivity.this);
        final TextView title=text("",23,WHITE,true), details=text("",13,WHITE,false);
        final TextView apply=button("Set wallpaper",true), trial=button("Try for a minute",false);
        final TextView countdown=button("",false);
        final TextView like, crop, destination, placement;
        final CropView big;
        final String[] screens={"Home screen","Lock screen","Both screens"};
        final int[] flags={WallpaperManager.FLAG_SYSTEM,WallpaperManager.FLAG_LOCK,
            WallpaperManager.FLAG_SYSTEM | WallpaperManager.FLAG_LOCK};
        int index, serial, screen;
        boolean editing, applying, trying, fit;
        Future<?> request;
        Bitmap current;
        android.os.CountDownTimer timer;

        TextView property(int icon,String name,String value,Runnable action) {
            LinearLayout row=line(false);
            row.setPadding(dp(12),0,dp(12),0);
            row.setBackground(shape(0xff222931,9));
            TextView key=text(name,14,WHITE,false);
            key.setCompoundDrawables(glyph(icon,WHITE,18),null,null,null);
            key.setCompoundDrawablePadding(dp(10));
            row.addView(key,new LinearLayout.LayoutParams(0,-1,1));
            TextView field=text(value,14,WHITE,false);
            field.setCompoundDrawables(null,null,glyph(Glyph.DOWN,MUTED,15),null);
            field.setCompoundDrawablePadding(dp(7));
            row.addView(field,-2,-1);
            row.setOnClickListener(v -> action.run());
            row.setContentDescription(name);
            row.setFocusable(true);
            LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,dp(43));
            lp.bottomMargin=dp(2);
            sheet.addView(row,lp);
            return field;
        }

        Viewer(int initial) {
            hideKeyboard();
            FrameLayout canvas = new FrameLayout(MainActivity.this);
            insets(canvas);
            big = new CropView(MainActivity.this, delta -> show(index+delta));
            big.setOnClickListener(v -> {
                if (current==null || applying || editing || trying) return;
                fit=!fit;
                placementLabel();
            });
            canvas.addView(big,-1,-1);
            head.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{0x98000000,0x00000000}));
            head.addView(tool(Glyph.BACK,"Back",dialog::dismiss),dp(48),dp(48));
            head.addView(new Space(MainActivity.this),new LinearLayout.LayoutParams(0,-1,1));
            like = tool(Glyph.HEART,"Add to favorites",() -> {
                toggle(photos.get(index));
                updateHeart();
            });
            head.addView(like,dp(48),dp(48));
            head.addView(tool(Glyph.MORE,"Wallpaper options",this::options),dp(48),dp(48));
            canvas.addView(head,-1,dp(58));
            details.setGravity(Gravity.CENTER);
            details.setPadding(dp(13),dp(8),dp(13),dp(8));
            details.setBackground(shape(0xd80b111a,14));
            details.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
            FrameLayout.LayoutParams info=new FrameLayout.LayoutParams(-2,-2,Gravity.TOP|Gravity.CENTER_HORIZONTAL);
            info.topMargin=dp(66);
            canvas.addView(details,info);

            GradientDrawable panel=shape(0xff191f26,0);
            float r=dp(24);
            panel.setCornerRadii(new float[]{r,r,r,r,0,0,0,0});
            panel.setStroke(dp(1),0xff38404c);
            sheetScroll.setBackground(panel);
            sheet.setPadding(dp(14),dp(9),dp(14),dp(16));
            View handle=new View(MainActivity.this);
            handle.setBackground(shape(0xff616872,3));
            LinearLayout.LayoutParams grip=new LinearLayout.LayoutParams(dp(43),dp(4));
            grip.gravity=Gravity.CENTER_HORIZONTAL;
            sheet.addView(handle,grip);
            title.setSingleLine(true);
            title.setEllipsize(TextUtils.TruncateAt.END);
            title.setPadding(dp(6),0,0,0);
            title.setOnClickListener(v -> info());
            sheet.addView(title,-1,dp(49));
            placement=property(Glyph.GRID,"Placement","Fill screen",this::placement);
            crop=property(Glyph.CROP,"Crop","Adjust",() -> edit(true));
            destination=property(Glyph.PHONE,"Destination",screens[0],this::destination);
            LinearLayout.LayoutParams primary=new LinearLayout.LayoutParams(-1,dp(49));
            primary.setMargins(0,dp(13),0,dp(9));
            apply.setTextSize(17);
            sheet.addView(apply,primary);
            trial.setOnClickListener(v -> tryWallpaper());
            sheet.addView(trial,-1,dp(46));
            sheetScroll.addView(sheet,-1,-2);
            int height=getResources().getConfiguration().screenHeightDp;
            canvas.addView(sheetScroll,new FrameLayout.LayoutParams(-1,
                height<515 ? dp(Math.max(128,height/2)) : -2,Gravity.BOTTOM));

            editor.setPadding(dp(12),dp(10),dp(12),dp(10));
            editor.setBackgroundColor(0xc810141c);
            TextView reset=button("Reset",false),done=button("Done",true);
            reset.setOnClickListener(v -> big.reset());
            done.setOnClickListener(v -> edit(false));
            editor.addView(reset,dp(92),dp(46));
            TextView hint=text("Drag and pinch",13,WHITE,false);
            hint.setGravity(Gravity.CENTER);
            editor.addView(hint,new LinearLayout.LayoutParams(0,-1,1));
            editor.addView(done,dp(92),dp(46));
            canvas.addView(editor,new FrameLayout.LayoutParams(-1,-2,Gravity.BOTTOM));

            clock.setGravity(Gravity.CENTER_HORIZONTAL);
            clock.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{0x6c000000,0x00000000,0x70000000}));
            clock.setPadding(0,dp(55),0,dp(42));
            TextClock time=new TextClock(MainActivity.this), date=new TextClock(MainActivity.this);
            time.setFormat12Hour("h:mm"); time.setFormat24Hour("HH:mm");
            date.setFormat12Hour("EEEE, MMM d"); date.setFormat24Hour("EEEE, MMM d");
            time.setTextSize(66); date.setTextSize(18);
            for (TextClock label : new TextClock[]{time,date}) {
                label.setTextColor(WHITE);
                label.setShadowLayer(9,0,3,Color.BLACK);
                clock.addView(label,-2,-2);
            }
            clock.addView(new Space(MainActivity.this),new LinearLayout.LayoutParams(-1,0,1));
            countdown.setOnClickListener(v -> endTrial());
            clock.addView(countdown,-2,dp(48));
            clock.setClickable(true);
            clock.setVisibility(View.GONE);
            canvas.addView(clock,-1,-1);

            dialog.setContentView(canvas);
            dialog.setOnKeyListener((d,k,event) -> {
                if (k!=KeyEvent.KEYCODE_BACK || (!editing && !trying && !applying)) return false;
                if (event.getAction()==KeyEvent.ACTION_UP) {
                    if (trying) endTrial();
                    else if (editing) edit(false);
                }
                return true;
            });
            dialog.setOnDismissListener(v -> {
                if (request!=null) request.cancel(true);
                if (timer!=null) timer.cancel();
                big.photo(null);
                current=null;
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
        void options() {
            new AlertDialog.Builder(MainActivity.this).setItems(
                new String[]{"Playlists","Image details"},(d,i) -> {
                    if (i==0) playlistPicker(photos.get(index)); else info();
                }).show();
        }
        void info() {
            Photo p=photos.get(index);
            new AlertDialog.Builder(MainActivity.this).setTitle(p.title)
                .setMessage(p.path+"\n"+p.size()+"  ·  "+(index+1)+" of "+photos.size())
                .setPositiveButton("Close",null).show();
        }
        void destination() {
            if (applying) return;
            new AlertDialog.Builder(MainActivity.this).setTitle("Destination")
                .setSingleChoiceItems(screens,screen,(d,i) -> {
                    screen=i;
                    destination.setText(screens[i]);
                    d.dismiss();
                }).show();
        }
        void placementLabel() {
            placement.setText(fit ? "Fit image" : "Fill screen");
            big.fit(fit);
        }
        void placement() {
            if (applying || current==null) return;
            String[] labels={"Fill screen","Fit image"};
            new AlertDialog.Builder(MainActivity.this).setTitle("Placement")
                .setSingleChoiceItems(labels,fit ? 1 : 0,(d,i) -> {
                    fit=i==1;
                    placementLabel();
                    d.dismiss();
                }).show();
        }
        void tryWallpaper() {
            if (current==null || applying) return;
            trying=true;
            big.fit(fit);
            sheetScroll.setVisibility(View.GONE);
            head.setVisibility(View.GONE);
            clock.setVisibility(View.VISIBLE);
            countdown.setText("End preview  ·  1:00");
            timer=new android.os.CountDownTimer(60000,500) {
                @Override public void onTick(long ms) {
                    long seconds=(ms+999)/1000;
                    countdown.setText(String.format(Locale.US,"End preview  ·  %d:%02d",seconds/60,seconds%60));
                }
                @Override public void onFinish() { endTrial(); }
            }.start();
        }
        void endTrial() {
            if (timer!=null) timer.cancel();
            trying=false;
            clock.setVisibility(View.GONE);
            sheetScroll.setVisibility(View.VISIBLE);
            head.setVisibility(View.VISIBLE);
        }
        void updateHeart() {
            boolean liked=likes.containsKey(photos.get(index).path);
            like.setContentDescription(liked ? "Remove from favorites" : "Add to favorites");
            like.setCompoundDrawables(null,glyph(liked ? Glyph.LIKED : Glyph.HEART,liked ? CYAN : WHITE,23),null,null);
        }
        void edit(boolean enabled) {
            if (applying || (enabled && current==null)) return;
            editing=enabled;
            fit=false;
            placement.setText("Fill screen");
            big.edit(enabled);
            head.setVisibility(enabled ? View.GONE : View.VISIBLE);
            sheetScroll.setVisibility(enabled ? View.GONE : View.VISIBLE);
            editor.setVisibility(enabled ? View.VISIBLE : View.GONE);
        }
        void ready(boolean enabled) {
            for (View view:new View[]{trial,apply,(View)crop.getParent(),(View)placement.getParent()}) {
                view.setEnabled(enabled); view.setAlpha(enabled ? 1 : .5f);
            }
        }
        void show(int next) {
            if (applying || editing || trying || next<0 || next>=photos.size()) return;
            if (request!=null) request.cancel(true);
            int generation=++serial;
            index=next;
            Photo photo=photos.get(index);
            title.setText(photo.title);
            selected=photo.path;
            updateHeart();
            edit(false);
            current=null;
            big.photo(small.get(photo.path));
            apply.setOnClickListener(null);
            apply.setText("Set wallpaper");
            ready(false);
            details.setVisibility(View.VISIBLE);
            details.setText("Loading · "+photo.size());
            request=full.submit(() -> {
                try {
                    Bitmap b=Catalog.image(getCacheDir(),photo,false);
                    ui(() -> {
                        if (!dialog.isShowing() || serial!=generation) return;
                        current=b;
                        big.photo(b);
                        details.setVisibility(View.GONE);
                        ready(true);
                        apply.setOnClickListener(v -> confirm());
                    });
                } catch (Exception ex) {
                    ui(() -> {
                        if (!dialog.isShowing() || serial!=generation) return;
                        details.setText(error(ex));
                        apply.setText("Retry");
                        apply.setEnabled(true); apply.setAlpha(1);
                        apply.setOnClickListener(v -> show(index));
                    });
                }
            });
        }
        void confirm() {
            if (current==null || applying) return;
            new AlertDialog.Builder(MainActivity.this).setTitle("Replace wallpaper?")
                .setMessage(screens[screen]+" · "+placement.getText())
                .setNegativeButton("Cancel",null)
                .setPositiveButton("Apply",(v,n) -> applyWallpaper(this,current,big.crop(),flags[screen]))
                .show();
        }
    }

    // Fit preserves the full photo on a letterboxed canvas. Crop coordinates
    // for Fill come directly from the gesture view, in source pixels.
    private Bitmap letterbox(Bitmap source,Point screen) {
        float ratio=(float)Math.min(1,Math.sqrt(4000000d/((long)screen.x*screen.y)));
        int w=Math.max(1,Math.round(screen.x*ratio)),h=Math.max(1,Math.round(screen.y*ratio));
        Bitmap result=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);
        Canvas canvas=new Canvas(result);
        canvas.drawColor(BG);
        float scale=Math.min(w/(float)source.getWidth(),h/(float)source.getHeight());
        float dx=(w-scale*source.getWidth())/2,dy=(h-scale*source.getHeight())/2;
        canvas.drawBitmap(source,null,new RectF(dx,dy,w-dx,h-dy),new Paint(Paint.FILTER_BITMAP_FLAG));
        return result;
    }
    private void applyWallpaper(Viewer preview, Bitmap b, Rect crop, int flags) {
        WallpaperManager service = WallpaperManager.getInstance(this);
        if (!service.isWallpaperSupported() || !service.isSetWallpaperAllowed()) {
            toast("Wallpaper changes are disabled on this device."); return;
        }
        Point screen=new Point();
        getWindowManager().getDefaultDisplay().getRealSize(screen);
        boolean fit=preview.fit;
        Photo photo=preview.photos.get(preview.index);
        preview.applying=true;
        preview.ready(false);
        preview.apply.setText("Applying…");
        full.submit(() -> {
            try {
                int screenFlag = flags == WallpaperManager.FLAG_LOCK
                    ? WallpaperManager.FLAG_LOCK : WallpaperManager.FLAG_SYSTEM;
                int previous = service.getWallpaperId(screenFlag);
                Bitmap image=fit ? letterbox(b,screen) : b;
                int changed = service.setBitmap(image, fit ? null : crop, false, flags);
                if (changed <= 0) throw new IOException("Wallpaper request declined.");
                int actual = service.getWallpaperId(screenFlag);
                android.util.Log.i("AllWallpeper", "Wallpaper IDs " + previous + " " + changed + " " + actual);
                ui(() -> {
                    history.remove(photo.path);
                    history.put(photo.path,photo);
                    while (history.size()>100) history.remove(history.keySet().iterator().next());
                    getPreferences(MODE_PRIVATE).edit().putString("history",encode(history).toString()).apply();
                    if (page==0) filter();
                    preview.dialog.dismiss();
                    toast("Wallpaper applied");
                });
            } catch (IOException | RuntimeException | OutOfMemoryError ex) {
                ui(() -> {
                    toast("Could not apply wallpaper. Check your device settings.");
                    preview.applying=false;
                    preview.ready(true);
                    preview.apply.setText("Set wallpaper");
                });
            }
        });
    }
}
