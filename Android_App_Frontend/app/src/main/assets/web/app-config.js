(function () {
  if (window.AndroidBridge) {
    document.documentElement.classList.add("smartintent-android");
  }

  const DEFAULT_MAIN_API = "http://192.168.1.100:8080";
  const DEFAULT_VOICE_API = "https://voice.smartintent.org";

  function normalizeBaseUrl(value, fallback) {
    const raw = (value || "").trim();
    if (!raw) return fallback;
    return raw.replace(/\/+$/, "");
  }

  function bridgeValue(methodName, fallback) {
    try {
      if (window.AndroidBridge && typeof window.AndroidBridge[methodName] === "function") {
        return normalizeBaseUrl(window.AndroidBridge[methodName](), fallback);
      }
    } catch (error) {
      console.warn("Android bridge unavailable:", error);
    }
    return normalizeBaseUrl(localStorage.getItem(methodName), fallback);
  }

  const config = {
    mainApiBaseUrl: bridgeValue("getMainApiBaseUrl", DEFAULT_MAIN_API),
    voiceApiBaseUrl: bridgeValue("getVoiceApiBaseUrl", DEFAULT_VOICE_API)
  };

  window.SmartIntentConfig = config;

  const originalFetch = window.fetch ? window.fetch.bind(window) : null;
  if (!originalFetch) return;

  function rewriteUrl(url) {
    return String(url)
      .replace(/^http:\/\/(?:127\.0\.0\.1|localhost):8080/i, config.mainApiBaseUrl)
      .replace(/^https:\/\/api\.smartintent\.org/i, config.mainApiBaseUrl)
      .replace(/^https:\/\/voice\.smartintent\.org/i, config.voiceApiBaseUrl);
  }

  window.fetch = function (input, init) {
    if (typeof input === "string") {
      return originalFetch(rewriteUrl(input), init);
    }

    if (input && typeof input.url === "string" && typeof Request !== "undefined" && input instanceof Request) {
      return originalFetch(new Request(rewriteUrl(input.url), input), init);
    }

    return originalFetch(input, init);
  };
})();
