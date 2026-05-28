package com.example.android_app_frontend;

import android.Manifest;
import android.annotation.SuppressLint;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.media.MediaRecorder;
import android.os.Bundle;
import android.view.Gravity;
import android.view.ViewGroup;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import androidx.activity.OnBackPressedCallback;
import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.content.ContextCompat;

import org.json.JSONObject;

import java.io.File;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends AppCompatActivity {
    private static final String WEB_ENTRY_URL = "file:///android_asset/web/index.html";
    private static final String PREFS_NAME = "smart_intent_android";
    private static final String KEY_MAIN_API = "main_api_base_url";
    private static final String KEY_VOICE_API = "voice_api_base_url";
    private static final String DEFAULT_MAIN_API = "http://192.168.1.100:8080";
    private static final String DEFAULT_VOICE_API = "https://voice.smartintent.org";
    private static final int REQUEST_RECORD_AUDIO = 1001;

    private WebView webView;
    private SharedPreferences preferences;
    private PermissionRequest pendingAudioPermissionRequest;
    private MediaRecorder mediaRecorder;
    private File currentRecordingFile;
    private long recordingStartedAt;
    private final ExecutorService voiceExecutor = Executors.newSingleThreadExecutor();

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        preferences = getSharedPreferences(PREFS_NAME, MODE_PRIVATE);

        try {
            webView = new WebView(this);
            webView.setLayoutParams(new ViewGroup.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.MATCH_PARENT
            ));
            webView.setBackgroundColor(Color.WHITE);

            WebSettings settings = webView.getSettings();
            settings.setJavaScriptEnabled(true);
            settings.setDomStorageEnabled(true);
            settings.setDatabaseEnabled(true);
            settings.setAllowFileAccess(true);
            settings.setAllowContentAccess(true);
            settings.setLoadWithOverviewMode(true);
            settings.setUseWideViewPort(true);
            settings.setMediaPlaybackRequiresUserGesture(false);
            settings.setMixedContentMode(WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE);

            webView.setWebViewClient(new WebViewClient());
            webView.setWebChromeClient(new WebChromeClient() {
                @Override
                public void onPermissionRequest(PermissionRequest request) {
                    runOnUiThread(() -> handleWebPermissionRequest(request));
                }
            });
            webView.addJavascriptInterface(new BackendConfigBridge(), "AndroidBridge");

            setContentView(webView);
            ensureAudioPermission();
            webView.loadUrl(WEB_ENTRY_URL);
            registerBackHandler();
        } catch (Throwable error) {
            showStartupError(error);
        }
    }

    private void showStartupError(Throwable error) {
        TextView errorView = new TextView(this);
        errorView.setLayoutParams(new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
        ));
        errorView.setGravity(Gravity.CENTER);
        errorView.setPadding(dp(24), dp(24), dp(24), dp(24));
        errorView.setTextColor(Color.rgb(34, 34, 34));
        errorView.setTextSize(16);
        errorView.setText("SmartIntent 启动失败\n\n"
                + "请确认手机已启用 Android System WebView / Chrome。\n\n"
                + error.getClass().getSimpleName() + ": " + error.getMessage());
        setContentView(errorView);
    }

    private void registerBackHandler() {
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                if (webView == null) {
                    finish();
                    return;
                }

                webView.evaluateJavascript(
                        "(function(){return !!(window.SmartIntentAppBack && window.SmartIntentAppBack());})()",
                        new ValueCallback<String>() {
                            @Override
                            public void onReceiveValue(String handled) {
                                if ("true".equals(handled)) {
                                    return;
                                }
                                if (webView != null && webView.canGoBack()) {
                                    webView.goBack();
                                    return;
                                }
                                finish();
                            }
                        }
                );
            }
        });
    }

    @Override
    protected void onDestroy() {
        releaseRecorder();
        voiceExecutor.shutdownNow();
        if (webView != null) {
            webView.removeJavascriptInterface("AndroidBridge");
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }

    private void ensureAudioPermission() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO)
                != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQUEST_RECORD_AUDIO);
        }
    }

    private void handleWebPermissionRequest(PermissionRequest request) {
        if (!requestWantsAudio(request)) {
            request.deny();
            return;
        }

        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO)
                == PackageManager.PERMISSION_GRANTED) {
            request.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE});
            return;
        }

        pendingAudioPermissionRequest = request;
        requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQUEST_RECORD_AUDIO);
    }

    private boolean requestWantsAudio(PermissionRequest request) {
        for (String resource : request.getResources()) {
            if (PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(resource)) {
                return true;
            }
        }
        return false;
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode != REQUEST_RECORD_AUDIO || pendingAudioPermissionRequest == null) {
            return;
        }

        PermissionRequest request = pendingAudioPermissionRequest;
        pendingAudioPermissionRequest = null;
        if (grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            request.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE});
        } else {
            request.deny();
        }
    }

    private void startNativeVoiceRecording() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO)
                != PackageManager.PERMISSION_GRANTED) {
            ensureAudioPermission();
            emitVoiceResult(false, "", "请先授予麦克风权限");
            return;
        }

        if (mediaRecorder != null) {
            return;
        }

        File outputFile = new File(getCacheDir(), "smartintent_voice_" + System.currentTimeMillis() + ".m4a");
        try {
            MediaRecorder recorder = new MediaRecorder();
            recorder.setAudioSource(MediaRecorder.AudioSource.MIC);
            recorder.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4);
            recorder.setAudioEncoder(MediaRecorder.AudioEncoder.AAC);
            recorder.setAudioSamplingRate(16000);
            recorder.setAudioEncodingBitRate(64000);
            recorder.setOutputFile(outputFile.getAbsolutePath());
            recorder.prepare();
            recorder.start();

            mediaRecorder = recorder;
            currentRecordingFile = outputFile;
            recordingStartedAt = System.currentTimeMillis();
        } catch (Throwable error) {
            releaseRecorder();
            outputFile.delete();
            emitVoiceResult(false, "", "录音启动失败: " + error.getMessage());
        }
    }

    private void stopNativeVoiceRecording() {
        MediaRecorder recorder = mediaRecorder;
        File audioFile = currentRecordingFile;
        long durationMs = System.currentTimeMillis() - recordingStartedAt;

        mediaRecorder = null;
        currentRecordingFile = null;

        if (recorder == null || audioFile == null) {
            return;
        }

        try {
            recorder.stop();
        } catch (RuntimeException error) {
            recorder.release();
            audioFile.delete();
            emitVoiceResult(false, "", "录音太短，请按住说完整指令");
            return;
        } finally {
            try {
                recorder.release();
            } catch (Throwable ignored) {
            }
        }

        if (!audioFile.exists() || durationMs < 500L) {
            audioFile.delete();
            emitVoiceResult(false, "", "录音太短，请重试");
            return;
        }

        uploadVoiceFile(audioFile);
    }

    private void releaseRecorder() {
        MediaRecorder recorder = mediaRecorder;
        mediaRecorder = null;
        currentRecordingFile = null;
        try {
            if (recorder != null) {
                recorder.release();
            }
        } catch (Throwable ignored) {
        }
    }

    private void uploadVoiceFile(File audioFile) {
        voiceExecutor.execute(() -> {
            try {
                String body = postAudioFile(audioFile);
                JSONObject json = new JSONObject(body);
                String text = json.optString("recognizedText", json.optString("text", "")).trim();
                if (text.isEmpty()) {
                    emitVoiceResult(false, "", "后端没有识别到内容");
                } else {
                    emitVoiceResult(true, text, "语音识别完成");
                }
            } catch (Throwable error) {
                emitVoiceResult(false, "", "语音识别失败: " + error.getMessage());
            } finally {
                audioFile.delete();
            }
        });
    }

    private String postAudioFile(File audioFile) throws Exception {
        String boundary = "----SmartIntentAndroid" + System.currentTimeMillis();
        HttpURLConnection connection = (HttpURLConnection) new URL(getVoiceApiBaseUrl() + "/transcribe").openConnection();
        connection.setRequestMethod("POST");
        connection.setConnectTimeout(10000);
        connection.setReadTimeout(120000);
        connection.setDoOutput(true);
        connection.setRequestProperty("Content-Type", "multipart/form-data; boundary=" + boundary);

        try (OutputStream output = connection.getOutputStream()) {
            writeUtf8(output, "--" + boundary + "\r\n");
            writeUtf8(output, "Content-Disposition: form-data; name=\"audio\"; filename=\"speech.m4a\"\r\n");
            writeUtf8(output, "Content-Type: audio/mp4\r\n\r\n");
            java.nio.file.Files.copy(audioFile.toPath(), output);
            writeUtf8(output, "\r\n--" + boundary + "--\r\n");
        }

        int code = connection.getResponseCode();
        java.io.InputStream stream = code >= 200 && code <= 299
                ? connection.getInputStream()
                : connection.getErrorStream();
        String body = "";
        if (stream != null) {
            try (java.util.Scanner scanner = new java.util.Scanner(stream, StandardCharsets.UTF_8.name()).useDelimiter("\\A")) {
                body = scanner.hasNext() ? scanner.next() : "";
            }
        }
        connection.disconnect();
        if (code < 200 || code > 299) {
            throw new IllegalStateException("HTTP " + code + " " + body);
        }
        return body;
    }

    private void writeUtf8(OutputStream output, String text) throws Exception {
        output.write(text.getBytes(StandardCharsets.UTF_8));
    }

    private void emitVoiceResult(boolean success, String text, String message) {
        if (webView == null) {
            return;
        }
        String script = "window.SmartIntentReceiveVoiceResult && window.SmartIntentReceiveVoiceResult("
                + success + ","
                + JSONObject.quote(text) + ","
                + JSONObject.quote(message) + ");";
        runOnUiThread(() -> {
            if (webView != null) {
                webView.evaluateJavascript(script, null);
            }
        });
    }

    private void showBackendDialog() {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        int padding = dp(20);
        layout.setPadding(padding, dp(8), padding, 0);

        EditText mainApiInput = new EditText(this);
        mainApiInput.setHint("例如：http://192.168.1.23:8080");
        mainApiInput.setSingleLine(true);
        mainApiInput.setText(getMainApiBaseUrl());
        layout.addView(mainApiInput);

        EditText voiceApiInput = new EditText(this);
        voiceApiInput.setHint("例如：https://voice.smartintent.org");
        voiceApiInput.setSingleLine(true);
        voiceApiInput.setText(getVoiceApiBaseUrl());
        layout.addView(voiceApiInput);

        new AlertDialog.Builder(this)
                .setTitle("后端服务地址")
                .setMessage("第一行是主 API，第二行是语音识别 API。")
                .setView(layout)
                .setNegativeButton("取消", null)
                .setPositiveButton("保存并刷新", (dialog, which) -> {
                    preferences.edit()
                            .putString(KEY_MAIN_API, normalizeBaseUrl(mainApiInput.getText().toString(), DEFAULT_MAIN_API))
                            .putString(KEY_VOICE_API, normalizeBaseUrl(voiceApiInput.getText().toString(), DEFAULT_VOICE_API))
                            .apply();
                    Toast.makeText(this, "后端地址已保存", Toast.LENGTH_SHORT).show();
                    webView.reload();
                })
                .show();
    }

    private String getMainApiBaseUrl() {
        return preferences.getString(KEY_MAIN_API, DEFAULT_MAIN_API);
    }

    private String getVoiceApiBaseUrl() {
        return preferences.getString(KEY_VOICE_API, DEFAULT_VOICE_API);
    }

    private String normalizeBaseUrl(String value, String fallback) {
        String trimmed = value == null ? "" : value.trim();
        if (trimmed.isEmpty()) {
            return fallback;
        }
        while (trimmed.endsWith("/")) {
            trimmed = trimmed.substring(0, trimmed.length() - 1);
        }
        return trimmed;
    }

    private int dp(int value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }

    public class BackendConfigBridge {
        @JavascriptInterface
        public String getMainApiBaseUrl() {
            return MainActivity.this.getMainApiBaseUrl();
        }

        @JavascriptInterface
        public String getVoiceApiBaseUrl() {
            return MainActivity.this.getVoiceApiBaseUrl();
        }

        @JavascriptInterface
        public void startVoiceRecording() {
            runOnUiThread(() -> {
                if (!isFinishing()) {
                    startNativeVoiceRecording();
                }
            });
        }

        @JavascriptInterface
        public void stopVoiceRecording() {
            runOnUiThread(() -> {
                if (!isFinishing()) {
                    stopNativeVoiceRecording();
                }
            });
        }

        @JavascriptInterface
        public void showBackendSettings() {
            runOnUiThread(() -> {
                if (!isFinishing()) {
                    showBackendDialog();
                }
            });
        }

        @JavascriptInterface
        public void reloadPage() {
            runOnUiThread(() -> {
                if (webView != null) {
                    webView.reload();
                }
            });
        }
    }
}
