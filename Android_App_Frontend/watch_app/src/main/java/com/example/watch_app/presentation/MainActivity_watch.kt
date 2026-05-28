package com.example.watch_app.presentation

import android.Manifest
import android.content.SharedPreferences
import android.content.pm.PackageManager
import android.media.MediaRecorder
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.wear.compose.foundation.lazy.TransformingLazyColumn
import androidx.wear.compose.foundation.lazy.rememberTransformingLazyColumnState
import androidx.wear.compose.material3.AppScaffold
import androidx.wear.compose.material3.Button
import androidx.wear.compose.material3.ButtonDefaults
import androidx.wear.compose.material3.ListHeader
import androidx.wear.compose.material3.MaterialTheme
import androidx.wear.compose.material3.ScreenScaffold
import androidx.wear.compose.material3.Text
import com.example.watch_app.presentation.theme.Android_App_FrontendTheme
import org.json.JSONObject
import java.io.File
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.time.LocalTime
import java.time.format.DateTimeFormatter
import java.util.concurrent.Executors

private const val PREFS_NAME = "smart_intent_wear"
private const val KEY_MAIN_API = "main_api_base_url"
private const val DEFAULT_MAIN_API = "https://api.smartintent.org"
private const val DEFAULT_VOICE_API = "https://voice.smartintent.org"
private val COMMAND_TIME_FORMATTER: DateTimeFormatter = DateTimeFormatter.ofPattern("HH:mm:ss")

class MainActivity_watch : ComponentActivity() {
    private lateinit var preferences: SharedPreferences
    private val executor = Executors.newSingleThreadExecutor()
    private val mainHandler = Handler(Looper.getMainLooper())

    private var apiBaseUrl by mutableStateOf(DEFAULT_MAIN_API)
    private var voiceApiBaseUrl by mutableStateOf(DEFAULT_VOICE_API)
    private var screen by mutableStateOf(WatchScreen.Home)
    private var isListening by mutableStateOf(false)
    private var isLoading by mutableStateOf(false)
    private var recognizedText by mutableStateOf("")
    private var statusMessage by mutableStateOf("按住麦克风说出指令")
    private var commandSummary by mutableStateOf("")
    private var pendingAction by mutableStateOf<PendingAction?>(null)
    private var sensorStatus by mutableStateOf(SensorStatus())
    private var deviceStatus by mutableStateOf(DeviceStatus())
    private var mediaRecorder: MediaRecorder? = null
    private var currentRecordingFile: File? = null
    private var recordingStartedAt: Long = 0L

    private val audioPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            if (granted) {
                statusMessage = "按住语音键开始录音"
            } else {
                statusMessage = "未获得麦克风权限"
            }
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        preferences = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        apiBaseUrl = preferences.getString(KEY_MAIN_API, DEFAULT_MAIN_API) ?: DEFAULT_MAIN_API

        setContent {
            Android_App_FrontendTheme {
                SmartIntentWearApp(
                    screen = screen,
                    apiBaseUrl = apiBaseUrl,
                    isListening = isListening,
                    isLoading = isLoading,
                    recognizedText = recognizedText,
                    statusMessage = statusMessage,
                    commandSummary = commandSummary,
                    pendingAction = pendingAction,
                    sensorStatus = sensorStatus,
                    deviceStatus = deviceStatus,
                    onVoicePressStart = { requestAudioThenRecord() },
                    onVoicePressEnd = { stopRecordingAndTranscribe() },
                    onTextCommand = { sendCommand(it) },
                    onRefresh = { fetchStatus() },
                    onConfirm = { confirmPendingAction() },
                    onCancel = {
                        pendingAction = null
                        commandSummary = ""
                        statusMessage = "已取消"
                    },
                    onToggleDevice = { device, turnOn -> toggleDevice(device, turnOn) },
                    onOpenSettings = { screen = WatchScreen.Settings },
                    onOpenHome = { screen = WatchScreen.Home },
                    onSaveApiBaseUrl = { saveApiBaseUrl(it) },
                )
            }
        }

        fetchStatus()
    }

    override fun onDestroy() {
        releaseRecorder()
        currentRecordingFile?.delete()
        executor.shutdownNow()
        super.onDestroy()
    }

    private fun requestAudioThenRecord() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) ==
            PackageManager.PERMISSION_GRANTED
        ) {
            startRecording()
        } else {
            audioPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
        }
    }

    private fun startRecording() {
        if (isLoading || isListening) return

        pendingAction = null
        commandSummary = ""
        recognizedText = ""

        val outputFile = File(cacheDir, "smartintent_voice_${System.currentTimeMillis()}.m4a")
        try {
            val recorder = createRecorder(outputFile)
            recorder.prepare()
            recorder.start()
            mediaRecorder = recorder
            currentRecordingFile = outputFile
            recordingStartedAt = System.currentTimeMillis()
            isListening = true
            statusMessage = "录音中，松开发送"
        } catch (error: Exception) {
            releaseRecorder()
            outputFile.delete()
            isListening = false
            statusMessage = "录音启动失败: ${error.message}"
        }
    }

    private fun stopRecordingAndTranscribe() {
        if (!isListening) return

        val recorder = mediaRecorder
        val audioFile = currentRecordingFile
        val durationMs = System.currentTimeMillis() - recordingStartedAt

        isListening = false
        mediaRecorder = null
        currentRecordingFile = null

        try {
            recorder?.stop()
        } catch (error: RuntimeException) {
            recorder?.release()
            audioFile?.delete()
            statusMessage = "录音太短，请按住说完整指令"
            return
        } finally {
            try {
                recorder?.release()
            } catch (_: Exception) {
            }
        }

        if (audioFile == null || !audioFile.exists() || durationMs < 500L) {
            audioFile?.delete()
            statusMessage = "录音太短，请重试"
            return
        }

        transcribeAudio(audioFile)
    }

    @Suppress("DEPRECATION")
    private fun createRecorder(outputFile: File): MediaRecorder {
        return MediaRecorder().apply {
            setAudioSource(MediaRecorder.AudioSource.MIC)
            setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
            setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
            setAudioSamplingRate(16000)
            setAudioEncodingBitRate(64000)
            setOutputFile(outputFile.absolutePath)
        }
    }

    private fun releaseRecorder() {
        val recorder = mediaRecorder
        mediaRecorder = null
        isListening = false
        try {
            recorder?.release()
        } catch (_: Exception) {
        }
    }

    private fun transcribeAudio(audioFile: File) {
        isLoading = true
        statusMessage = "上传语音识别"
        postAudioFile("/transcribe", audioFile) { result ->
            audioFile.delete()
            isLoading = false
            result.onSuccess { body ->
                val response = JSONObject(body)
                val text = response.optString("recognizedText", response.optString("text", "")).trim()
                if (text.isBlank()) {
                    statusMessage = "后端没有识别到内容"
                    return@onSuccess
                }

                recognizedText = text
                statusMessage = "识别完成，发送指令"
                sendCommand(text)
            }.onFailure {
                statusMessage = "语音识别失败: ${it.message}"
            }
        }
    }

    private fun sendCommand(text: String) {
        val instruction = text.trim()
        if (instruction.isBlank()) {
            statusMessage = "请输入指令"
            return
        }

        isLoading = true
        pendingAction = null
        commandSummary = ""
        recognizedText = instruction
        statusMessage = "发送到后端"
        val payload = JSONObject()
            .put("userInstruction", instruction)
            .put("timestamp", LocalTime.now().format(COMMAND_TIME_FORMATTER))
        postJson("/command", payload) { result ->
            isLoading = false
            result.onSuccess { body ->
                val response = JSONObject(body)
                commandSummary = response.optString("summary", "已收到后端响应")
                val rulePayload = response.optJSONObject("rule_payload")
                val intentResult = response.optJSONObject("intent_result")
                val actionResult = intentResult?.optJSONArray("result")
                when {
                    rulePayload != null -> {
                        statusMessage = "保存规则中"
                        confirmRule(rulePayload)
                    }
                    actionResult != null && actionResult.length() > 0 -> {
                        statusMessage = "执行指令中"
                        executeIntent(actionResult)
                    }
                    else -> {
                        pendingAction = null
                        statusMessage = "没有可执行动作"
                        fetchStatus()
                    }
                }
            }.onFailure {
                commandSummary = ""
                statusMessage = "发送失败: ${it.message}"
            }
        }
    }

    private fun executeIntent(actionResult: org.json.JSONArray) {
        isLoading = true
        pendingAction = null
        postJson("/execute-intent", JSONObject().put("result", actionResult)) { result ->
            isLoading = false
            result.onSuccess {
                commandSummary = ""
                fetchStatus("执行成功，状态已更新")
            }.onFailure {
                statusMessage = "执行失败: ${it.message}"
            }
        }
    }

    private fun confirmRule(rulePayload: JSONObject) {
        isLoading = true
        pendingAction = null
        postJson("/confirm-rule", JSONObject().put("rule_payload", rulePayload)) { result ->
            isLoading = false
            result.onSuccess {
                commandSummary = ""
                fetchStatus("规则已保存，状态已更新")
            }.onFailure {
                statusMessage = "规则保存失败: ${it.message}"
            }
        }
    }

    private fun confirmPendingAction() {
        val action = pendingAction ?: return
        isLoading = true
        statusMessage = "执行中"
        val path: String
        val payload: JSONObject
        when (action) {
            is PendingAction.Rule -> {
                path = "/confirm-rule"
                payload = JSONObject().put("rule_payload", JSONObject(action.rulePayloadJson))
            }

            is PendingAction.Intent -> {
                path = "/execute-intent"
                payload = JSONObject().put("result", org.json.JSONArray(action.resultJson))
            }
        }

        postJson(path, payload) { result ->
            isLoading = false
            pendingAction = null
            result.onSuccess {
                statusMessage = "执行成功"
                commandSummary = ""
                fetchStatus("执行成功，状态已更新")
            }.onFailure {
                statusMessage = "执行失败: ${it.message}"
            }
        }
    }

    private fun fetchStatus(successMessage: String = "状态已更新") {
        getJson("/all-status") { result ->
            result.onSuccess { body ->
                val json = JSONObject(body)
                sensorStatus = SensorStatus.fromJson(json)
                deviceStatus = DeviceStatus.fromJson(json)
                statusMessage = successMessage
            }.onFailure {
                statusMessage = "状态获取失败，显示本地默认值"
            }
        }
    }

    private fun toggleDevice(device: WatchDevice, turnOn: Boolean) {
        val value = if (turnOn) "on" else "off"
        val payload = JSONObject()
            .put("message", "Turn $value ${device.label}")
            .put("deviceId", device.backendDeviceId)
            .put("status", value)
            .put("action", if (turnOn) "turn_on" else "turn_off")

        when (device) {
            WatchDevice.Light -> payload.put("brightness", if (turnOn) deviceStatus.lightBrightness else JSONObject.NULL)
            WatchDevice.Ac -> {
                payload.put("temperature", if (turnOn) deviceStatus.acTemperature else JSONObject.NULL)
                payload.put("mode", if (turnOn) "cool" else JSONObject.NULL)
                payload.put("fanSpeed", JSONObject.NULL)
            }
            WatchDevice.Humidifier -> payload.put("level", if (turnOn) deviceStatus.humidifierLevel else JSONObject.NULL)
        }

        isLoading = true
        postJson(device.controlPath, payload) { result ->
            isLoading = false
            result.onSuccess {
                statusMessage = "${device.label} 已${if (turnOn) "开启" else "关闭"}"
                fetchStatus()
            }.onFailure {
                statusMessage = "${device.label} 控制失败: ${it.message}"
            }
        }
    }

    private fun saveApiBaseUrl(value: String) {
        apiBaseUrl = normalizeBaseUrl(value)
        preferences.edit().putString(KEY_MAIN_API, apiBaseUrl).apply()
        statusMessage = "后端地址已保存"
        screen = WatchScreen.Home
        fetchStatus()
    }

    private fun getJson(path: String, callback: (Result<String>) -> Unit) {
        executor.execute {
            val result = runCatching {
                val connection = URL(apiBaseUrl + path).openConnection() as HttpURLConnection
                connection.requestMethod = "GET"
                connection.connectTimeout = 7000
                connection.readTimeout = 10000
                readResponse(connection)
            }
            mainHandler.post { callback(result) }
        }
    }

    private fun postJson(path: String, payload: JSONObject, callback: (Result<String>) -> Unit) {
        executor.execute {
            val result = runCatching {
                val connection = URL(apiBaseUrl + path).openConnection() as HttpURLConnection
                connection.requestMethod = "POST"
                connection.connectTimeout = 10000
                connection.readTimeout = if (path == "/command") 120000 else 30000
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "application/json")
                OutputStreamWriter(connection.outputStream).use { it.write(payload.toString()) }
                readResponse(connection)
            }
            mainHandler.post { callback(result) }
        }
    }

    private fun postAudioFile(path: String, audioFile: File, callback: (Result<String>) -> Unit) {
        executor.execute {
            val result = runCatching {
                val boundary = "----SmartIntentWear${System.currentTimeMillis()}"
                val connection = URL(voiceApiBaseUrl + path).openConnection() as HttpURLConnection
                connection.requestMethod = "POST"
                connection.connectTimeout = 10000
                connection.readTimeout = 120000
                connection.doOutput = true
                connection.setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")

                connection.outputStream.buffered().use { output ->
                    fun writePart(text: String) {
                        output.write(text.toByteArray(Charsets.UTF_8))
                    }

                    writePart("--$boundary\r\n")
                    writePart("Content-Disposition: form-data; name=\"audio\"; filename=\"speech.m4a\"\r\n")
                    writePart("Content-Type: audio/mp4\r\n\r\n")
                    audioFile.inputStream().use { input -> input.copyTo(output) }
                    writePart("\r\n--$boundary--\r\n")
                }

                readResponse(connection)
            }
            mainHandler.post { callback(result) }
        }
    }

    private fun readResponse(connection: HttpURLConnection): String {
        val code = connection.responseCode
        val stream = if (code in 200..299) connection.inputStream else connection.errorStream
        val body = stream?.bufferedReader()?.use { it.readText() }.orEmpty()
        connection.disconnect()
        if (code !in 200..299) {
            throw IllegalStateException("HTTP $code ${body.take(80)}")
        }
        return body
    }

    private fun normalizeBaseUrl(value: String): String {
        val trimmed = value.trim().ifBlank { DEFAULT_MAIN_API }
        return trimmed.trimEnd('/')
    }

}

@Composable
private fun SmartIntentWearApp(
    screen: WatchScreen,
    apiBaseUrl: String,
    isListening: Boolean,
    isLoading: Boolean,
    recognizedText: String,
    statusMessage: String,
    commandSummary: String,
    pendingAction: PendingAction?,
    sensorStatus: SensorStatus,
    deviceStatus: DeviceStatus,
    onVoicePressStart: () -> Unit,
    onVoicePressEnd: () -> Unit,
    onTextCommand: (String) -> Unit,
    onRefresh: () -> Unit,
    onConfirm: () -> Unit,
    onCancel: () -> Unit,
    onToggleDevice: (WatchDevice, Boolean) -> Unit,
    onOpenSettings: () -> Unit,
    onOpenHome: () -> Unit,
    onSaveApiBaseUrl: (String) -> Unit,
) {
    AppScaffold {
        when (screen) {
            WatchScreen.Home -> HomeScreen(
                isListening = isListening,
                isLoading = isLoading,
                recognizedText = recognizedText,
                statusMessage = statusMessage,
                commandSummary = commandSummary,
                pendingAction = pendingAction,
                sensorStatus = sensorStatus,
                deviceStatus = deviceStatus,
                onVoicePressStart = onVoicePressStart,
                onVoicePressEnd = onVoicePressEnd,
                onTextCommand = onTextCommand,
                onRefresh = onRefresh,
                onConfirm = onConfirm,
                onCancel = onCancel,
                onToggleDevice = onToggleDevice,
                onOpenSettings = onOpenSettings,
            )

            WatchScreen.Settings -> SettingsScreen(
                apiBaseUrl = apiBaseUrl,
                onSave = onSaveApiBaseUrl,
                onBack = onOpenHome,
            )
        }
    }
}

@Composable
private fun HomeScreen(
    isListening: Boolean,
    isLoading: Boolean,
    recognizedText: String,
    statusMessage: String,
    commandSummary: String,
    pendingAction: PendingAction?,
    sensorStatus: SensorStatus,
    deviceStatus: DeviceStatus,
    onVoicePressStart: () -> Unit,
    onVoicePressEnd: () -> Unit,
    onTextCommand: (String) -> Unit,
    onRefresh: () -> Unit,
    onConfirm: () -> Unit,
    onCancel: () -> Unit,
    onToggleDevice: (WatchDevice, Boolean) -> Unit,
    onOpenSettings: () -> Unit,
) {
    val listState = rememberTransformingLazyColumnState()
    ScreenScaffold(scrollState = listState) { contentPadding ->
        TransformingLazyColumn(
            state = listState,
            contentPadding = contentPadding,
            modifier = Modifier.fillMaxSize()
        ) {
            item {
                ListHeader {
                    Text("SmartIntent", fontWeight = FontWeight.Bold)
                }
            }
            item {
                VoicePanel(
                    isListening = isListening,
                    isLoading = isLoading,
                    recognizedText = recognizedText,
                    statusMessage = statusMessage,
                    commandSummary = commandSummary,
                    pendingAction = pendingAction,
                    onVoicePressStart = onVoicePressStart,
                    onVoicePressEnd = onVoicePressEnd,
                    onTextCommand = onTextCommand,
                    onConfirm = onConfirm,
                    onCancel = onCancel,
                )
            }
            item {
                SectionTitle("传感器")
            }
            item {
                SensorGrid(sensorStatus)
            }
            item {
                SectionTitle("快捷控制")
            }
            item {
                DeviceRow(
                    label = "灯光",
                    value = "${deviceStatus.lightBrightness}/5",
                    isOn = deviceStatus.lightOn,
                    onToggle = { onToggleDevice(WatchDevice.Light, !deviceStatus.lightOn) },
                )
            }
            item {
                DeviceRow(
                    label = "空调",
                    value = "${deviceStatus.acTemperature}C",
                    isOn = deviceStatus.acOn,
                    onToggle = { onToggleDevice(WatchDevice.Ac, !deviceStatus.acOn) },
                )
            }
            item {
                DeviceRow(
                    label = "加湿器",
                    value = "${deviceStatus.humidifierLevel}/5",
                    isOn = deviceStatus.humidifierOn,
                    onToggle = { onToggleDevice(WatchDevice.Humidifier, !deviceStatus.humidifierOn) },
                )
            }
            item {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 12.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    SmallActionButton("刷新", Modifier.weight(1f), onClick = onRefresh)
                    SmallActionButton("设置", Modifier.weight(1f), onClick = onOpenSettings)
                }
            }
        }
    }
}

@Composable
private fun VoicePanel(
    isListening: Boolean,
    isLoading: Boolean,
    recognizedText: String,
    statusMessage: String,
    commandSummary: String,
    pendingAction: PendingAction?,
    onVoicePressStart: () -> Unit,
    onVoicePressEnd: () -> Unit,
    onTextCommand: (String) -> Unit,
    onConfirm: () -> Unit,
    onCancel: () -> Unit,
) {
    var textCommand by remember { mutableStateOf("") }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp)
            .background(
                brush = Brush.verticalGradient(
                    listOf(Color(0xFF16383A), Color(0xFF102020))
                ),
                shape = RoundedCornerShape(24.dp)
            )
            .padding(12.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Box(
            modifier = Modifier
                .size(72.dp)
                .clip(CircleShape)
                .background(if (isListening) Color(0xFF26C6DA) else Color(0xFF1E6B64))
                .border(BorderStroke(2.dp, Color(0xFFB7FFF2)), CircleShape)
                .pointerInput(isLoading) {
                    detectTapGestures(
                        onPress = {
                            if (isLoading) return@detectTapGestures
                            onVoicePressStart()
                            try {
                                tryAwaitRelease()
                            } finally {
                                onVoicePressEnd()
                            }
                        }
                    )
                },
            contentAlignment = Alignment.Center
        ) {
            Text(if (isListening) "松" else "按", fontSize = 22.sp, fontWeight = FontWeight.Bold)
        }
        Spacer(Modifier.height(8.dp))
        BasicTextField(
            value = textCommand,
            onValueChange = { textCommand = it },
            textStyle = TextStyle(color = Color.White, fontSize = 13.sp, textAlign = TextAlign.Center),
            modifier = Modifier
                .fillMaxWidth()
                .background(Color(0xFF0F2425), RoundedCornerShape(14.dp))
                .padding(horizontal = 10.dp, vertical = 8.dp),
            singleLine = true,
            decorationBox = { innerTextField ->
                Box(contentAlignment = Alignment.Center) {
                    if (textCommand.isBlank()) {
                        Text(
                            text = "Type command",
                            color = Color(0xFF8FB6B2),
                            fontSize = 12.sp,
                            textAlign = TextAlign.Center
                        )
                    }
                    innerTextField()
                }
            }
        )
        Spacer(Modifier.height(8.dp))
        SmallActionButton(
            label = "Send text",
            modifier = Modifier.fillMaxWidth(),
            enabled = !isLoading && textCommand.isNotBlank()
        ) {
            val command = textCommand.trim()
            if (command.isNotBlank()) {
                onTextCommand(command)
                textCommand = ""
            }
        }
        Spacer(Modifier.height(8.dp))
        Text(
            text = if (isLoading) "处理中..." else statusMessage,
            fontSize = 13.sp,
            textAlign = TextAlign.Center,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )
        if (recognizedText.isNotBlank()) {
            Text(
                text = recognizedText,
                color = Color(0xFFE8FFF8),
                fontSize = 12.sp,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(top = 6.dp),
                maxLines = 3,
                overflow = TextOverflow.Ellipsis
            )
        }
        if (commandSummary.isNotBlank()) {
            Text(
                text = commandSummary,
                color = Color(0xFFFFF3B0),
                fontSize = 12.sp,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(top = 6.dp),
                maxLines = 3,
                overflow = TextOverflow.Ellipsis
            )
        }
        if (pendingAction != null) {
            Row(
                modifier = Modifier.padding(top = 8.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                SmallActionButton("确认", Modifier.weight(1f), onClick = onConfirm)
                SmallActionButton("取消", Modifier.weight(1f), onClick = onCancel)
            }
        }
    }
}

@Composable
private fun SensorGrid(sensorStatus: SensorStatus) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            MetricTile("温度", "${sensorStatus.temperature}C", Modifier.weight(1f))
            MetricTile("湿度", "${sensorStatus.humidity}%", Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            MetricTile("空气", "${sensorStatus.indoorAqi}", Modifier.weight(1f))
            MetricTile("CO2", "${sensorStatus.co2}", Modifier.weight(1f))
        }
    }
}

@Composable
private fun MetricTile(label: String, value: String, modifier: Modifier = Modifier) {
    Column(
        modifier = modifier
            .background(Color(0xFF20252A), RoundedCornerShape(18.dp))
            .padding(vertical = 10.dp, horizontal = 8.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text(label, color = Color(0xFFA8B4B9), fontSize = 11.sp)
        Text(value, fontWeight = FontWeight.Bold, fontSize = 16.sp, maxLines = 1)
    }
}

@Composable
private fun DeviceRow(label: String, value: String, isOn: Boolean, onToggle: () -> Unit) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp)
            .background(Color(0xFF181C20), RoundedCornerShape(20.dp))
            .clickable(onClick = onToggle)
            .padding(12.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(Modifier.weight(1f)) {
            Text(label, fontSize = 14.sp, fontWeight = FontWeight.Medium)
            Text(value, fontSize = 11.sp, color = Color(0xFFA8B4B9))
        }
        Box(
            modifier = Modifier
                .width(44.dp)
                .height(28.dp)
                .clip(RoundedCornerShape(16.dp))
                .background(if (isOn) Color(0xFF2FC6A3) else Color(0xFF4B5157)),
            contentAlignment = if (isOn) Alignment.CenterEnd else Alignment.CenterStart
        ) {
            Box(
                Modifier
                    .padding(3.dp)
                    .size(22.dp)
                    .clip(CircleShape)
                    .background(Color.White)
            )
        }
    }
}

@Composable
private fun SettingsScreen(
    apiBaseUrl: String,
    onSave: (String) -> Unit,
    onBack: () -> Unit,
) {
    var text by remember(apiBaseUrl) { mutableStateOf(apiBaseUrl) }
    val listState = rememberTransformingLazyColumnState()
    ScreenScaffold(scrollState = listState) { contentPadding ->
        TransformingLazyColumn(
            state = listState,
            contentPadding = contentPadding,
            modifier = Modifier.fillMaxSize()
        ) {
            item {
                ListHeader { Text("后端设置") }
            }
            item {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 12.dp)
                        .background(Color(0xFF181C20), RoundedCornerShape(20.dp))
                        .padding(12.dp)
                ) {
                    Text("API 地址", fontSize = 12.sp, color = Color(0xFFA8B4B9))
                    BasicTextField(
                        value = text,
                        onValueChange = { text = it },
                        textStyle = TextStyle(color = Color.White, fontSize = 13.sp),
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(top = 6.dp)
                            .background(Color(0xFF0F1215), RoundedCornerShape(12.dp))
                            .padding(10.dp),
                        singleLine = true
                    )
                }
            }
            item {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 12.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    SmallActionButton("保存", Modifier.weight(1f)) { onSave(text) }
                    SmallActionButton("返回", Modifier.weight(1f), onClick = onBack)
                }
            }
        }
    }
}

@Composable
private fun SectionTitle(text: String) {
    Text(
        text = text,
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 18.dp, vertical = 2.dp),
        color = Color(0xFFA8B4B9),
        fontSize = 12.sp,
        fontWeight = FontWeight.Medium
    )
}

@Composable
private fun SmallActionButton(
    label: String,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    onClick: () -> Unit,
) {
    Button(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier.height(42.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = Color(0xFF234B47),
            contentColor = Color.White
        )
    ) {
        Text(label, fontSize = 12.sp, maxLines = 1)
    }
}

private enum class WatchScreen {
    Home,
    Settings
}

private sealed class PendingAction {
    data class Intent(val resultJson: String) : PendingAction()
    data class Rule(val rulePayloadJson: String) : PendingAction()
}

private enum class WatchDevice(
    val label: String,
    val backendDeviceId: String,
    val controlPath: String,
) {
    Light("light", "light", "/light/control"),
    Ac("air conditioner", "ac", "/ac/control"),
    Humidifier("humidifier", "humidifier", "/humidifier/control")
}

private data class SensorStatus(
    val temperature: Int = 28,
    val humidity: Int = 30,
    val indoorAqi: Int = 80,
    val co2: Int = 800,
) {
    companion object {
        fun fromJson(json: JSONObject): SensorStatus {
            return SensorStatus(
                temperature = json.optJSONObject("temperatureSensor")?.optInt("currentTemperature", 28) ?: 28,
                humidity = json.optJSONObject("humiditySensor")?.optInt("currentHumidity", 30) ?: 30,
                indoorAqi = json.optJSONObject("indoorPollutionSensor")?.optInt("currentPollution", 80)
                    ?: json.optJSONObject("pollutionSensor")?.optInt("currentPollution", 80)
                    ?: 80,
                co2 = json.optJSONObject("co2Sensor")?.optInt("currentCO2", 800) ?: 800,
            )
        }
    }
}

private data class DeviceStatus(
    val lightOn: Boolean = false,
    val lightBrightness: Int = 1,
    val acOn: Boolean = false,
    val acTemperature: Int = 22,
    val humidifierOn: Boolean = false,
    val humidifierLevel: Int = 1,
) {
    companion object {
        fun fromJson(json: JSONObject): DeviceStatus {
            val light = json.optJSONObject("light")
            val ac = json.optJSONObject("airConditioner")
            val humidifier = json.optJSONObject("humidifier")
            return DeviceStatus(
                lightOn = light?.optString("status") == "on",
                lightBrightness = light?.optInt("brightness", 1) ?: 1,
                acOn = ac?.optString("status") == "on",
                acTemperature = ac?.optInt("temperature", 22) ?: 22,
                humidifierOn = humidifier?.optString("status") == "on",
                humidifierLevel = humidifier?.optInt("level", 1) ?: 1,
            )
        }
    }
}
