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
import org.json.JSONObject;
import org.json.JSONException;

final class Catalog {
    private static final String API = "https://api.github.com/repos/skrepka56/all-wallpaper/git/trees/";
    private static final String RAW = "https://raw.githubusercontent.com/skrepka56/all-wallpaper/main/";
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
        String source() { return path.contains("/") ? path.split("/", 2)[0].replace("--", " / ") : "Library"; }
        String size() {
            return bytes >= MB ? String.format(Locale.getDefault(), "%.1f MB", bytes / (double) MB)
                : ((bytes + 1023) / 1024) + " KB";
        }
        JSONArray json() { return new JSONArray().put(path).put(bytes).put(title); }
        static Photo from(JSONArray entry) throws JSONException {
            return new Photo(entry.getString(0), entry.getLong(1), entry.getString(2));
        }
    }

    static final class Listing {
        final Map<String, String> folders = new TreeMap<>();
        final List<Photo> photos = new ArrayList<>();
        boolean partial;
    }

    static boolean temporary(Exception e) {
        return e instanceof java.net.UnknownHostException || e instanceof java.net.SocketException
            || e instanceof java.net.SocketTimeoutException || e instanceof EOFException
            || e instanceof java.net.NoRouteToHostException || e instanceof TransientHttpFailure;
    }
    private static final class TransientHttpFailure extends IOException {
        TransientHttpFailure(int status) { super("GitHub is temporarily unavailable (" + status + ")."); }
    }

    private static HttpURLConnection open(String address) throws IOException {
        if (Thread.currentThread().isInterrupted()) throw new InterruptedIOException();
        HttpURLConnection c = (HttpURLConnection)new URL(address).openConnection();
        c.setConnectTimeout(12000);
        c.setReadTimeout(22000);
        if (address.endsWith("/catalog.json") || address.equals(API + "main"))
            c.setRequestProperty("Cache-Control", "no-cache");
        c.setRequestProperty("User-Agent", "All-Wallpaper-Android/2.0.1");
        try {
            int status = c.getResponseCode();
            if (status == 403 || status == 429) throw new IOException("GitHub request limit reached. Please try again later.");
            if (status == 404) throw new IOException("File not found. Refresh the library.");
            if (status == 502 || status == 503 || status == 504) throw new TransientHttpFailure(status);
            if (status != 200) throw new IOException("GitHub returned status " + status + ".");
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

    // Validate paths before resolving them against the fixed repository URL.
    static Listing read(InputStream stream) throws IOException, JSONException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        byte[] buf = new byte[16384];
        int length;
        while ((length = stream.read(buf)) != -1) {
            if (bytes.size() + length > 12 * MB) throw new IOException("The catalog is too large.");
            bytes.write(buf, 0, length);
        }
        JSONObject json = new JSONObject(bytes.toString("UTF-8"));
        Listing result = new Listing();
        JSONArray folders = json.getJSONArray("folders");
        JSONArray choices = json.getJSONArray("chosen");
        for (int i = 0; i < folders.length(); i++) {
            JSONObject item = folders.getJSONObject(i);
            String name = item.getString("path"), sha = item.getString("sha");
            if (!name.isEmpty() && !name.startsWith(".") && !name.contains("/") && sha.matches("[a-f0-9]{40,64}"))
                result.folders.put(name, sha);
        }
        for (int i = 0; i < choices.length(); i++) {
            Photo p = Photo.from(choices.getJSONArray(i));
            if (p.bytes > 0 && isPhoto(p.path)) result.photos.add(p);
        }
        return result;
    }

    static Listing latest() throws IOException, JSONException {
        HttpURLConnection c = open(RAW + ".wallpaper/catalog.json");
        try (InputStream stream = c.getInputStream()) {
            return read(stream);
        } finally { c.disconnect(); }
    }

    // Read the directory listing as a stream. No checkout and no file bodies.
    static Listing list(String folder, String sha) throws IOException {
        boolean root = folder.isEmpty();
        if (!root && !sha.matches("[0-9a-f]{40,64}")) throw new IOException("Please refresh the library.");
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
                        if (root && type.equals("tree") && !path.startsWith(".") && !path.contains("/")) {
                            result.folders.put(path, hash);
                        } else if (type.equals("blob") && !mode.equals("120000") && bytes > 0 && isPhoto(path)) {
                            if (result.photos.size() < 50000) result.photos.add(new Photo(root ? path : folder + "/" + path, bytes, ""));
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
        if (photo.bytes > limit) throw new IOException("This image is too large for this device.");
        File file = File.createTempFile("wall-", ".part", cache);
        try {
            HttpURLConnection c = open(RAW + Uri.encode(photo.path, "/"));
            try (InputStream stream = c.getInputStream(); OutputStream dst = new FileOutputStream(file)) {
                long length = 0;
                byte[] data = new byte[32768];
                int n;
                while ((n = stream.read(data)) != -1) {
                    if (Thread.currentThread().isInterrupted()) throw new InterruptedIOException();
                    if ((length += n) > limit) throw new IOException("The file is too large.");
                    dst.write(data, 0, n);
                }
            } finally { c.disconnect(); }
            BitmapFactory.Options opts = new BitmapFactory.Options();
            opts.inJustDecodeBounds = true;
            BitmapFactory.decodeFile(file.getPath(), opts);
            int w = opts.outWidth, h = opts.outHeight;
            if (w <= 0 || h <= 0) throw new IOException("Unable to read the image.");
            long maxPixels = thumbnail ? 280000 : Math.min(10000000, Runtime.getRuntime().maxMemory() / 24);
            int factor = 1;
            while ((long) (w / factor) * (h / factor) > maxPixels || (Math.max(w,h) / factor) > (thumbnail ? 1024 : 8192))
                factor *= 2;
            opts.inJustDecodeBounds = false;
            opts.inSampleSize = factor;
            Bitmap bitmap = BitmapFactory.decodeFile(file.getPath(), opts);
            if (bitmap == null) throw new IOException("This device cannot open this image format.");
            return bitmap;
        } catch (OutOfMemoryError ex) {
            throw new IOException("Insufficient memory to open this image.");
        } finally { file.delete(); }
    }
}
