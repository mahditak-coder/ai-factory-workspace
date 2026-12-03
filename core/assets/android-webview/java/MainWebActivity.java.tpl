package __PACKAGE__;

import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.util.HashMap;

/** Offline WebView host for Factory-generated Web / 2D / 3D products. */
public class MainWebActivity extends Activity {
    private static final String ORIGIN = "https://app.local/";
    private static final String TAG = "AIFactoryWebView";
    private WebView web;
    private TextView error;
    private final StringBuilder diagnostics = new StringBuilder();

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        error = new TextView(this);
        error.setVisibility(TextView.GONE);
        web = new WebView(this);
        root.addView(error);
        root.addView(web, new LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.MATCH_PARENT, 1f));
        setContentView(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setAllowFileAccessFromFileURLs(false);
        s.setAllowUniversalAccessFromFileURLs(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);

        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                String url = r.getUrl().toString();
                if (!url.startsWith(ORIGIN)) {
                    return new WebResourceResponse("text/plain", "UTF-8",
                        new ByteArrayInputStream("blocked".getBytes()));
                }
                String path = url.substring(ORIGIN.length());
                int q = path.indexOf('?');
                if (q >= 0) path = path.substring(0, q);
                if (path.length() == 0) path = "index.html";
                try {
                    InputStream in = MainWebActivity.this.getAssets().open(path);
                    return new WebResourceResponse(mime(path), "UTF-8", in);
                } catch (Exception e) {
                    // Never hand a missing LOCAL asset to the network. A real
                    // 404 keeps the app offline and keeps the page error-free.
                    recordDiagnostic("missing-local-asset: " + path);
                    return new WebResourceResponse("text/plain", "UTF-8", 404,
                        "Not Found", new HashMap<String, String>(),
                        new ByteArrayInputStream("missing-local-asset".getBytes()));
                }
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                return !r.getUrl().toString().startsWith(ORIGIN);
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                String url = String.valueOf(r.getUrl());
                if (r.isForMainFrame() && url.startsWith(ORIGIN)) {
                    showError(String.valueOf(e.getDescription()));
                } else {
                    recordDiagnostic("subresource-error: " + localPath(url) + " : "
                        + e.getDescription());
                }
            }

            @Override
            public void onReceivedHttpError(WebView v, WebResourceRequest r,
                                            WebResourceResponse response) {
                if (r.isForMainFrame()) {
                    showError("HTTP " + response.getStatusCode());
                } else {
                    recordDiagnostic("subresource-http-" + response.getStatusCode()
                        + ": " + localPath(String.valueOf(r.getUrl())));
                }
            }
        });
        web.loadUrl(ORIGIN + "index.html");
    }

    private static String localPath(String url) {
        return url.startsWith(ORIGIN) ? url.substring(ORIGIN.length()) : "external";
    }

    private void recordDiagnostic(String message) {
        if (diagnostics.length() > 4000) diagnostics.setLength(0);
        diagnostics.append(message).append('\n');
        Log.w(TAG, message);   // no credential, no full URL, no page content
    }

    private void showError(String message) {
        error.setVisibility(TextView.VISIBLE);
        error.setText("خطای بارگذاری: " + message);
    }

    private static String mime(String path) {
        String p = path.toLowerCase();
        if (p.endsWith(".html") || p.endsWith(".htm")) return "text/html";
        if (p.endsWith(".css")) return "text/css";
        if (p.endsWith(".js") || p.endsWith(".mjs")) return "application/javascript";
        if (p.endsWith(".json")) return "application/json";
        if (p.endsWith(".wasm")) return "application/wasm";
        if (p.endsWith(".glb")) return "model/gltf-binary";
        if (p.endsWith(".gltf")) return "model/gltf+json";
        if (p.endsWith(".svg")) return "image/svg+xml";
        if (p.endsWith(".png")) return "image/png";
        if (p.endsWith(".jpg") || p.endsWith(".jpeg")) return "image/jpeg";
        if (p.endsWith(".webp")) return "image/webp";
        if (p.endsWith(".wav")) return "audio/wav";
        if (p.endsWith(".mp3")) return "audio/mpeg";
        if (p.endsWith(".woff") || p.endsWith(".woff2")) return "font/woff";
        if (p.endsWith(".ttf")) return "font/ttf";
        return "application/octet-stream";
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (web != null) web.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (web != null) web.onResume();
    }

    @Override
    protected void onDestroy() {
        if (web != null) web.destroy();
        super.onDestroy();
    }
}
