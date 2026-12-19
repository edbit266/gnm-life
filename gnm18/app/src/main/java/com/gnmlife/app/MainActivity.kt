package com.gnmlife.app

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.speech.RecognizerIntent
import android.webkit.JavascriptInterface
import android.net.Uri
import android.os.Bundle
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.graphics.BitmapFactory
import android.util.Base64
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity

class MainActivity : AppCompatActivity() {
    private lateinit var webView: WebView
    private var filePathCallback: ValueCallback<Array<Uri>>? = null
    private var pendingSharedText: String? = null

    private val speechLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK) {
            val matches = result.data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
            val spoken = matches?.firstOrNull().orEmpty()
            val encoded = org.json.JSONObject.quote(spoken)
            if (::webView.isInitialized) webView.evaluateJavascript("window.GNMLifeVoice && window.GNMLifeVoice.receive($encoded)", null)
        }
    }

    inner class AndroidOcrBridge {
        @JavascriptInterface
        fun recognizeImage(dataUrl: String) {
            runOnUiThread {
                try {
                    val encoded = dataUrl.substringAfter(",", "")
                    if (encoded.isBlank()) throw IllegalArgumentException("Пустое изображение")
                    val bytes = Base64.decode(encoded, Base64.DEFAULT)
                    val bitmap = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                        ?: throw IllegalArgumentException("Не удалось прочитать изображение")
                    val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
                    recognizer.process(InputImage.fromBitmap(bitmap, 0))
                        .addOnSuccessListener { result ->
                            val text = result.text
                            val quoted = org.json.JSONObject.quote(text)
                            webView.evaluateJavascript("window.GNMLifeOcr && window.GNMLifeOcr.receive($quoted)", null)
                            recognizer.close()
                            bitmap.recycle()
                        }
                        .addOnFailureListener {
                            webView.evaluateJavascript("window.GNMLifeOcr && window.GNMLifeOcr.receive('')", null)
                            recognizer.close()
                            bitmap.recycle()
                        }
                } catch (_: Exception) {
                    webView.evaluateJavascript("window.GNMLifeOcr && window.GNMLifeOcr.receive('')", null)
                }
            }
        }
    }

    inner class AndroidVoiceBridge {
        @JavascriptInterface
        fun startListening() {
            runOnUiThread {
                val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
                    putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    putExtra(RecognizerIntent.EXTRA_LANGUAGE, "ru-RU")
                    putExtra(RecognizerIntent.EXTRA_PROMPT, "Скажите, что найти в ГНМ Life")
                }
                try { speechLauncher.launch(intent) }
                catch (_: Exception) { webView.evaluateJavascript("window.GNMLifeVoice && window.GNMLifeVoice.receive('')", null) }
            }
        }
    }

    private val fileChooserLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        val callback = filePathCallback
        filePathCallback = null
        if (callback == null) return@registerForActivityResult
        if (result.resultCode == Activity.RESULT_OK && result.data != null) {
            val dataUri = result.data?.data
            val clipData = result.data?.clipData
            if (clipData != null && clipData.itemCount > 0) {
                callback.onReceiveValue(Array(clipData.itemCount) { i -> clipData.getItemAt(i).uri })
            } else if (dataUri != null) callback.onReceiveValue(arrayOf(dataUri))
            else callback.onReceiveValue(null)
        } else callback.onReceiveValue(null)
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        pendingSharedText = extractSharedText(intent)
        webView = WebView(this)
        setContentView(webView)
        val settings: WebSettings = webView.settings
        settings.javaScriptEnabled = true
        settings.domStorageEnabled = true
        settings.databaseEnabled = true
        settings.allowFileAccess = true
        settings.allowContentAccess = true
        settings.cacheMode = WebSettings.LOAD_DEFAULT
        webView.addJavascriptInterface(AndroidVoiceBridge(), "AndroidVoice")
        webView.addJavascriptInterface(AndroidOcrBridge(), "AndroidOcr")
        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: android.webkit.WebResourceRequest?): Boolean {
                val target = request?.url ?: return false
                if (target.scheme == "file" && target.path?.startsWith("/android_asset/") == true) return false
                return try {
                    startActivity(Intent(Intent.ACTION_VIEW, target))
                    true
                } catch (_: Exception) { true }
            }
            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
                deliverSharedText()
            }
        }
        webView.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(view: WebView?, callback: ValueCallback<Array<Uri>>?, params: FileChooserParams?): Boolean {
                filePathCallback?.onReceiveValue(null)
                filePathCallback = callback
                val chooser = params?.createIntent() ?: Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "*/*"
                }
                return try {
                    fileChooserLauncher.launch(chooser)
                    true
                } catch (_: Exception) {
                    filePathCallback = null
                    false
                }
            }
        }
        webView.loadUrl("file:///android_asset/gnm-life.html")
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (webView.canGoBack()) webView.goBack() else {
                    isEnabled = false
                    onBackPressedDispatcher.onBackPressed()
                }
            }
        })
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        pendingSharedText = extractSharedText(intent)
        deliverSharedText()
    }

    private fun extractSharedText(intent: Intent?): String? {
        if (intent?.action != Intent.ACTION_SEND) return null
        val shared = intent.getCharSequenceExtra(Intent.EXTRA_TEXT)?.toString()?.trim()
        val subject = intent.getStringExtra(Intent.EXTRA_SUBJECT)?.trim().orEmpty()
        return listOf(subject, shared).filter { it.isNotBlank() }.distinct().joinToString("\n")
            .takeIf { it.isNotBlank() }
    }

    private fun deliverSharedText() {
        val value = pendingSharedText ?: return
        if (!::webView.isInitialized) return
        val encoded = org.json.JSONObject.quote(value)
        webView.evaluateJavascript("window.GNMLifeImport && window.GNMLifeImport.receive($encoded)", null)
        pendingSharedText = null
    }
}
