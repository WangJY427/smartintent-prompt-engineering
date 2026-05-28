# SmartIntent Android App

This folder contains the Android phone app and Wear OS companion app for SmartIntent.

## Structure

- `app/`: Android WebView app that packages the SmartIntent web dashboard.
- `watch_app/`: native Wear OS app built with Kotlin and Wear Compose.
- `app/src/main/assets/web/`: bundled dashboard files used by the phone app.

## Backend Settings

The phone app includes a backend settings button on the main screen. Set the API base URL to the machine running the backend, for example:

```text
http://192.168.1.100:8080
```

The app reloads the WebView after saving the backend address.

## Build

```powershell
.\gradlew.bat assembleDebug
```

Debug APK output:

```text
app/build/outputs/apk/debug/app-debug.apk
```
