<script setup>
import { onMounted, ref } from "vue";
import { ArrowDownToLine } from "@lucide/vue";
import { tsParticles } from "@tsparticles/engine";
import { loadSlim } from "@tsparticles/slim";
import { animate, stagger } from "animejs";

const raw = window.__IPAWIND__ || {};
const app = {
  appName: raw.appName || "App",
  installUrl: raw.installUrl || "#",
};
const hint = ref("");

function reducedMotion() {
  return (
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

async function initParticles() {
  if (reducedMotion()) return;
  try {
    await loadSlim(tsParticles);
    await tsParticles.load({
      id: "tsparticles",
      options: {
        fullScreen: { enable: true, zIndex: 0 },
        detectRetina: true,
        fpsLimit: 60,
        background: { color: "transparent" },
        particles: {
          number: { value: 90, density: { enable: true } },
          color: { value: ["#ffffff", "#b9a8ff", "#7ee8ff"] },
          shape: { type: "circle" },
          opacity: {
            value: { min: 0.16, max: 0.62 },
            animation: { enable: true, speed: 0.45, sync: false },
          },
          size: { value: { min: 0.7, max: 2.2 } },
          links: {
            enable: true,
            distance: 155,
            color: "#9f8cff",
            opacity: 0.18,
            width: 0.65,
            triangles: { enable: false },
          },
          move: {
            enable: true,
            speed: 0.45,
            direction: "none",
            random: true,
            straight: false,
            outModes: { default: "out" },
          },
        },
        interactivity: {
          detectsOn: "window",
          events: {
            onHover: { enable: true, mode: "grab" },
            onClick: { enable: false },
            resize: { enable: true },
          },
          modes: {
            grab: {
              distance: 170,
              links: { opacity: 0.35, color: "#c7c7d1" },
            },
          },
        },
      },
    });
  } catch (err) {
    console.warn("tsParticles init failed", err);
  }
}

function playIntro() {
  if (reducedMotion()) return;
  try {
    animate(".reveal", {
      opacity: [0, 1],
      translateY: [12, 0],
      duration: 700,
      delay: stagger(70, { start: 80 }),
      ease: "outExpo",
    });
  } catch (err) {
    console.warn("anime.js intro failed", err);
    document.querySelectorAll(".reveal").forEach((el) => {
      el.style.opacity = "1";
      el.style.transform = "none";
    });
  }
}

function isIOS() {
  const ua = navigator.userAgent || "";
  return (
    /iPhone|iPad|iPod/i.test(ua) ||
    (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1)
  );
}

function isTelegramWebApp() {
  const wa = window.Telegram && window.Telegram.WebApp;
  return Boolean(
    wa &&
      typeof wa.openLink === "function" &&
      (wa.initData || (wa.platform && wa.platform !== "unknown"))
  );
}

function isRealSafari() {
  if (!isIOS()) return false;
  const ua = navigator.userAgent || "";
  return (
    /Safari\//.test(ua) &&
    !/Telegram/i.test(ua) &&
    !/(CriOS|FxiOS|EdgiOS|OPiOS|YaBrowser|DuckDuckGo|GSA)\//i.test(ua) &&
    !window.TelegramWebviewProxy &&
    !isTelegramWebApp()
  );
}

function externalPageUrl() {
  return `${window.location.origin}${window.location.pathname}?auto=1`;
}

function handoffToSafari() {
  hint.value = "opening safari…";
  window.location.href = `x-safari-${externalPageUrl()}`;
  window.setTimeout(() => {
    if (!document.hidden) {
      hint.value = "if safari didn't open, tap ··· and choose open in browser";
    }
  }, 1500);
}

function onInstallPress() {
  if (reducedMotion()) return;
  try {
    animate("#install-btn", { scale: [1, 0.96, 1], duration: 260, ease: "inOutQuad" });
  } catch (err) {
    console.warn("anime.js button animation failed", err);
  }
}

function onInstallClick(event) {
  onInstallPress();

  if (!isIOS()) {
    event.preventDefault();
    hint.value = "installation is available on iphone / ipad in safari";
    return;
  }

  // Telegram Mini App: openLink(id) opens the system browser on iOS.
  if (isTelegramWebApp()) {
    event.preventDefault();
    hint.value = "opening safari…";
    try {
      window.Telegram.WebApp.openLink(externalPageUrl());
    } catch (err) {
      console.warn("Telegram openLink failed", err);
      handoffToSafari();
      return;
    }
    window.setTimeout(() => {
      if (!document.hidden) {
        hint.value = "if safari didn't open, tap ··· and choose open in browser";
      }
    }, 1500);
    return;
  }

  // Other iOS in-app browsers (Telegram webview, Chrome iOS, etc.) swallow
  // itms-services:// — hop to real Safari via the x-safari-https scheme.
  if (!isRealSafari()) {
    event.preventDefault();
    handoffToSafari();
  }
}

onMounted(async () => {
  document.title = `${app.appName} - install`;
  try {
    window.Telegram?.WebApp?.ready?.();
  } catch (err) {
    console.warn("Telegram WebApp ready failed", err);
  }
  await initParticles();
  playIntro();

  // Opened in Safari after the in-app hand-off: continue the install automatically.
  try {
    const params = new URLSearchParams(window.location.search);
    if (params.get("auto") === "1" && isIOS() && isRealSafari()) {
      hint.value = "starting installation…";
      window.setTimeout(() => {
        window.location.href = app.installUrl;
      }, 300);
    }
  } catch (err) {
    console.warn("auto-install failed", err);
  }
});
</script>

<template>
  <div class="page">
    <div class="bg" aria-hidden="true">
      <span class="blob blob-a"></span>
      <span class="blob blob-b"></span>
      <span class="blob blob-c"></span>
      <span class="grid"></span>
    </div>
    <div id="tsparticles" class="particles" aria-hidden="true"></div>
    <div class="vignette" aria-hidden="true"></div>

    <main class="card">
      <h1 class="reveal">{{ app.appName }}</h1>
      <a
        id="install-btn"
        class="install reveal"
        :href="app.installUrl"
        role="button"
        @click="onInstallClick"
        @pointerdown="onInstallPress"
      >
        <ArrowDownToLine :size="17" :stroke-width="2.2" aria-hidden="true" />
        install
      </a>
      <p v-if="hint" class="hint">{{ hint }}</p>
    </main>
  </div>
</template>
