package app.allwallpeper.gallery;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.util.JsonReader;
import android.util.JsonToken;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONException;

final class Catalog {
    private static final String API = "https://api.github.com/repos/skrepka56/all-wallpeper/git/trees/";
    private static final String RAW = "https://raw.githubusercontent.com/skrepka56/all-wallpeper/main/";
    static final int MB = 1024 * 1024;

    static final class Photo {
        final String path, title;
        final long bytes;
        Photo(String path, long bytes, String name) {
            this.path = path;
            this.bytes = bytes;
            String base = path.substring(path.lastIndexOf('/') + 1);
            this.title = name.isEmpty() ? base.substring(0, Math.max(0, base.lastIndexOf('.'))).replace('_',' ') : name;
        }
        String source() { return path.split("/", 2)[0].replace("--", " / "); }
        String size() {
            return bytes >= MB ? String.format(Locale.getDefault(), "%.1f МБ", bytes / (double) MB)
                : ((bytes + 1023) / 1024) + " КБ";
        }
        JSONArray json() { return new JSONArray().put(path).put(bytes).put(title); }
        static Photo from(JSONArray entry) throws JSONException {
            return new Photo(entry.getString(0), entry.getLong(1), entry.getString(2));
        }
    }

    static final class Listing {
        final Map<String, String> folders = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        final List<Photo> photos = new ArrayList<>();
        boolean partial;
    }

    static boolean temporary(Exception e) {
        return e instanceof java.net.UnknownHostException || e instanceof java.net.SocketException
            || e instanceof java.net.SocketTimeoutException || e instanceof EOFException
            || e instanceof java.net.NoRouteToHostException || e instanceof TransientHttpFailure;
    }
    private static final class TransientHttpFailure extends IOException {
        TransientHttpFailure(int status) { super("GitHub временно недоступен (" + status + ")."); }
    }

    private static HttpURLConnection open(String address) throws IOException {
        if (Thread.currentThread().isInterrupted()) throw new InterruptedIOException();
        HttpURLConnection c = (HttpURLConnection)new URL(address).openConnection();
        c.setConnectTimeout(12000);
        c.setReadTimeout(22000);
        c.setRequestProperty("User-Agent", "All-Wallpeper-Android/1.2");
        try {
            int status = c.getResponseCode();
            if (status == 403 || status == 429) throw new IOException("GitHub временно ограничил запросы. Повторите позже.");
            if (status == 404) throw new IOException("Файл не найден. Обновите список коллекций.");
            if (status == 502 || status == 503 || status == 504) throw new TransientHttpFailure(status);
            if (status != 200) throw new IOException("GitHub ответил кодом " + status + ".");
            return c;
        } catch (IOException ex) {
            c.disconnect();
            throw ex;
        }
    }

    private static boolean isPhoto(String path) {
        String p = path.toLowerCase(Locale.ROOT);
        return (p.endsWith(".jpg") || p.endsWith(".jpeg") || p.endsWith(".webp") || p.endsWith(".png"))
            && !p.startsWith("/") && !p.startsWith(".") && !p.contains("/.") && !p.contains("//");
    }

    // Read the directory listing as a stream. No checkout and no file bodies.
    static Listing list(String folder, String sha) throws IOException {
        boolean root = folder.isEmpty();
        if (!root && !sha.matches("[0-9a-f]{40,64}")) throw new IOException("Обновите список коллекций.");
        HttpURLConnection c = open(API + (root ? "main" : sha + "?recursive=1"));
        Listing result = new Listing();
        try (JsonReader json = new JsonReader(new InputStreamReader(c.getInputStream(), "UTF-8"))) {
            json.beginObject();
            while (json.hasNext()) {
                String name = json.nextName();
                if (name.equals("truncated")) {
                    result.partial |= json.nextBoolean();
                } else if (name.equals("tree")) {
                    json.beginArray();
                    while (json.hasNext()) {
                        if (Thread.currentThread().isInterrupted()) throw new InterruptedIOException();
                        String path = "", type = "", hash = "", mode = "";
                        long bytes = 0;
                        json.beginObject();
                        while (json.hasNext()) {
                            String key = json.nextName();
                            if (json.peek() == JsonToken.NULL) { json.nextNull(); continue; }
                            switch (key) {
                                case "path": path = json.nextString(); break;
                                case "type": type = json.nextString(); break;
                                case "mode": mode = json.nextString(); break;
                                case "sha": hash = json.nextString(); break;
                                case "size": bytes = json.nextLong(); break;
                                default: json.skipValue();
                            }
                        }
                        json.endObject();
                        if (root && type.equals("tree") && path.contains("--") && !path.contains("/")) {
                            result.folders.put(path, hash);
                        } else if (!root && type.equals("blob") && !mode.equals("120000") && bytes > 0 && isPhoto(path)) {
                            if (result.photos.size() < 50000) result.photos.add(new Photo(folder + "/" + path, bytes, ""));
                            else result.partial = true;
                        }
                    }
                    json.endArray();
                } else json.skipValue();
            }
            json.endObject();
        } finally { c.disconnect(); }
        return result;
    }

    // Buffer a single file on private temporary storage, then sample before decoding.
    static Bitmap image(File cache, Photo photo, boolean thumbnail) throws IOException {
        long limit = (thumbnail ? 3L : 100L) * MB;
        if (photo.bytes > limit) throw new IOException("Изображение слишком большое для просмотра на устройстве.");
        File file = File.createTempFile("wall-", ".part", cache);
        try {
            HttpURLConnection c = open(RAW + Uri.encode(photo.path, "/"));
            try (InputStream stream = c.getInputStream(); OutputStream dst = new FileOutputStream(file)) {
                long length = 0;
                byte[] data = new byte[32768];
                int n;
                while ((n = stream.read(data)) != -1) {
                    if (Thread.currentThread().isInterrupted()) throw new InterruptedIOException();
                    if ((length += n) > limit) throw new IOException("Файл слишком большой.");
                    dst.write(data, 0, n);
                }
            } finally { c.disconnect(); }
            BitmapFactory.Options opts = new BitmapFactory.Options();
            opts.inJustDecodeBounds = true;
            BitmapFactory.decodeFile(file.getPath(), opts);
            int w = opts.outWidth, h = opts.outHeight;
            if (w <= 0 || h <= 0) throw new IOException("Не удалось прочитать изображение.");
            long maxPixels = thumbnail ? 280000 : Math.min(10000000, Runtime.getRuntime().maxMemory() / 24);
            int factor = 1;
            while ((long) (w / factor) * (h / factor) > maxPixels || (Math.max(w,h) / factor) > (thumbnail ? 1024 : 8192))
                factor *= 2;
            opts.inJustDecodeBounds = false;
            opts.inSampleSize = factor;
            Bitmap bitmap = BitmapFactory.decodeFile(file.getPath(), opts);
            if (bitmap == null) throw new IOException("Этот формат недоступен на устройстве.");
            return bitmap;
        } catch (OutOfMemoryError ex) {
            throw new IOException("Недостаточно памяти для этого изображения.");
        } finally { file.delete(); }
    }
}
