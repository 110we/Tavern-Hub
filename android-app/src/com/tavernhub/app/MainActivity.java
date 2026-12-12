package com.tavernhub.app;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.speech.tts.TextToSpeech;
import android.view.Window;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import java.util.Locale;

public class MainActivity extends Activity {
    private static final int FILE_CHOOSER_REQ = 1001;

    private WebView webView;
    private TavernLocalServer localServer;
    private TextToSpeech tts;
    private boolean ttsReady = false;
    private ValueCallback<Uri[]> fileCallback;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        getWindow().setStatusBarColor(0xFF120d26);
        getWindow().setNavigationBarColor(0xFF120d26);

        tts = new TextToSpeech(this, status -> {
            if (status == TextToSpeech.SUCCESS) {
                ttsReady = true;
                tts.setLanguage(Locale.SIMPLIFIED_CHINESE);
            }
        });

        try {
            TavernStore store = new TavernStore(this);
            localServer = new TavernLocalServer(this, store);
            localServer.start();
        } catch (Exception e) {
            Toast.makeText(this, "启动本地酒馆服务失败: " + e.getMessage(), Toast.LENGTH_LONG).show();
            finish();
            return;
        }

        webView = new WebView(this);
        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setDatabaseEnabled(true);
        ws.setAllowFileAccess(true);
        ws.setMediaPlaybackRequiresUserGesture(false);
        ws.setBuiltInZoomControls(false);

        webView.addJavascriptInterface(new AndroidTtsBridge(), "AndroidTTS");
        webView.setWebViewClient(new WebViewClient());
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onPermissionRequest(PermissionRequest request) {
                request.grant(request.getResources());
            }

            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> cb, FileChooserParams params) {
                if (fileCallback != null) fileCallback.onReceiveValue(null);
                fileCallback = cb;
                Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("*/*");
                String[] accept = params != null ? params.getAcceptTypes() : null;
                boolean wantsMedia = false;
                if (accept != null) {
                    for (String t : accept) {
                        if (t != null && (t.contains("image") || t.contains("video"))) {
                            wantsMedia = true;
                            break;
                        }
                    }
                }
                if (wantsMedia) {
                    intent.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"image/*", "video/*"});
                }
                startActivityForResult(Intent.createChooser(intent, wantsMedia ? "选择图片或视频" : "选择文件"), FILE_CHOOSER_REQ);
                return true;
            }
        });

        setContentView(webView);
        webView.loadUrl("http://127.0.0.1:" + localServer.getPort() + "/");
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode == FILE_CHOOSER_REQ && fileCallback != null) {
            Uri[] result = (resultCode == RESULT_OK && data != null && data.getData() != null)
                    ? new Uri[]{data.getData()} : null;
            fileCallback.onReceiveValue(result);
            fileCallback = null;
            return;
        }
        super.onActivityResult(requestCode, resultCode, data);
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        if (tts != null) {
            tts.stop();
            tts.shutdown();
        }
        if (localServer != null) {
            localServer.stop();
        }
        super.onDestroy();
    }

    private class AndroidTtsBridge {
        @JavascriptInterface
        public void speak(String text, String lang, float speed, float pitch) {
            if (!ttsReady || tts == null || text == null || text.trim().isEmpty()) return;
            runOnUiThread(() -> {
                Locale locale = Locale.SIMPLIFIED_CHINESE;
                if (lang != null) {
                    if (lang.startsWith("en")) locale = Locale.US;
                    else if (lang.startsWith("ja")) locale = Locale.JAPAN;
                    else if (lang.equalsIgnoreCase("zh-TW")) locale = Locale.TRADITIONAL_CHINESE;
                }
                tts.setLanguage(locale);
                tts.setSpeechRate(Math.max(0.5f, Math.min(2.0f, speed)));
                tts.setPitch(Math.max(0.5f, Math.min(2.0f, pitch)));
                tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "tavern-tts");
            });
        }

        @JavascriptInterface
        public void stop() {
            if (tts != null) {
                runOnUiThread(() -> tts.stop());
            }
        }
    }
}
