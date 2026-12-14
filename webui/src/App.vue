<script setup>
import { onMounted } from "vue";
import { ArrowDownToLine } from "@lucide/vue";
import { tsParticles } from "@tsparticles/engine";
import { loadSlim } from "@tsparticles/slim";
import { animate, stagger } from "animejs";

const raw = window.__IPAWIND__ || {};
const app = {
  appName: raw.appName || "App",
  installUrl: raw.installUrl || "#",
};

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
          color: { value: ["#ffffff", "#c7c7d1", "#8f8f9c"] },
          shape: { type: "circle" },
          opacity: {
            value: { min: 0.16, max: 0.62 },
            animation: { enable: true, speed: 0.45, sync: false },
          },
          size: { value: { min: 0.7, max: 2.2 } },
          links: {
            enable: true,
            distance: 155,
            color: "#8a8a99",
            opacity: 0.24,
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
  return /iPhone|iPad|iPod/i.test(ua);
}

function isInAppBrowser() {
  const ua = navigator.userAgent || "";
  return (
    /Telegram/i.test(ua) ||
    Boolean(window.TelegramWebviewProxy) ||
    Boolean(window.Telegram && window.Telegram.WebApp) ||
    !/Safari\//.test(ua)
  );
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
  // iOS WebViews (including Telegram's in-app browser) swallow itms-services://.
  // Hop to real Safari via the x-safari-https scheme, then install there.
  if (isIOS() && isInAppBrowser()) {
    event.preventDefault();
    const target = new URL(window.location.href);
    target.searchParams.set("auto", "1");
    window.location.href = `x-safari-${target.toString()}`;
  }
}

onMounted(async () => {
  document.title = `${app.appName} - install`;
  await initParticles();
  playIntro();

  // Opened in Safari after the in-app hand-off: continue the install automatically.
  try {
    const params = new URLSearchParams(window.location.search);
    if (params.get("auto") === "1" && isIOS() && !isInAppBrowser()) {
      window.setTimeout(() => {
        window.location.href = app.installUrl;
      }, 250);
    }
  } catch (err) {
    console.warn("auto-install failed", err);
  }
});
</script>

<template>
  <div class="page">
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
    </main>
  </div>
</template>
