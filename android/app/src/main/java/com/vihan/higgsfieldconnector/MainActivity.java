package com.vihan.higgsfieldconnector;

import android.app.Activity;
import android.os.Bundle;
import android.webkit.WebSettings;
import android.webkit.WebView;

/** Offline WebView shell over the bundled app/ UI (assets).
 *  No JavaScript bridge is exposed and no network permission is requested,
 *  so no API key can leak through this layer. Dry-run validation runs
 *  locally against the embedded catalog; nothing is ever submitted. */
public class MainActivity extends Activity {
    private WebView webView;

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        webView = new WebView(this);
        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(false);   // never persist keys/data in WebView
        s.setAllowFileAccess(true);      // bundled assets only
        s.setAllowContentAccess(false);
        setContentView(webView);
        webView.loadUrl("file:///android_asset/index.html");
    }

    @Override public void onBackPressed() {
        if (webView != null && webView.canGoBack()) webView.goBack();
        else super.onBackPressed();
    }
}
