<script setup>
import { onMounted } from "vue";
import { ArrowDownToLine, Download } from "@lucide/vue";
import { tsParticles } from "@tsparticles/engine";
import { loadSlim } from "@tsparticles/slim";
import { animate, stagger } from "animejs";

const raw = window.__IPAWIND__ || {};
const app = {
  appName: raw.appName || "App",
  bundleId: raw.bundleId || "",
  version: raw.version || "1.0.0",
  size: raw.size || "",
  ipaUrl: raw.ipaUrl || "#",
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
          number: { value: 46, density: { enable: true } },
          color: { value: ["#ffffff", "#9a9aa6", "#6b6b78"] },
          shape: { type: "circle" },
          opacity: { value: { min: 0.08, max: 0.42 }, animation: { enable: true, speed: 0.35, sync: false } },
          size: { value: { min: 0.5, max: 1.8 } },
          links: {
            enable: true,
            distance: 135,
            color: "#6f6f7c",
            opacity: 0.14,
            width: 0.6,
            triangles: { enable: false },
          },
          move: {
            enable: true,
            speed: 0.28,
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
              distance: 150,
              links: { opacity: 0.22, color: "#9a9aa6" },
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
  animate(".reveal", {
    opacity: [0, 1],
    translateY: [12, 0],
    duration: 700,
    delay: stagger(55, { start: 80 }),
    ease: "outExpo",
  });
}

function install() {
  const btn = document.getElementById("install-btn");
  if (btn && !reducedMotion()) {
    animate(btn, { scale: [1, 0.965, 1], duration: 260, ease: "inOutQuad" });
    window.setTimeout(() => {
      window.location.href = app.installUrl;
    }, 90);
    return;
  }
  window.location.href = app.installUrl;
}

onMounted(async () => {
  document.title = `${app.appName} - Install`;
  await initParticles();
  playIntro();
});
</script>

<template>
  <div class="page">
    <div id="tsparticles" class="particles" aria-hidden="true"></div>
    <div class="vignette" aria-hidden="true"></div>

    <main class="card">
      <div class="icon reveal">
        <Download :size="26" :stroke-width="1.8" aria-hidden="true" />
      </div>
      <p class="eyebrow reveal">Signed build</p>
      <h1 class="reveal">{{ app.appName }}</h1>
      <p class="sub reveal">Ready to install on your device.</p>

      <div class="meta reveal">
        <div class="row">
          <span class="k">Bundle ID</span>
          <span class="v">{{ app.bundleId }}</span>
        </div>
        <div class="row">
          <span class="k">Version</span>
          <span class="v">{{ app.version }}</span>
        </div>
        <div class="row">
          <span class="k">Size</span>
          <span class="v">{{ app.size }}</span>
        </div>
        <div class="row">
          <span class="k">Status</span>
          <span class="v status"><span class="dot"></span>Signed</span>
        </div>
      </div>

      <button id="install-btn" class="install reveal" type="button" @click="install">
        <ArrowDownToLine :size="17" :stroke-width="2.2" aria-hidden="true" />
        Install
      </button>
      <a class="link reveal" :href="app.ipaUrl">Download IPA</a>
      <p class="foot reveal">If installation does not start, tap Install again.</p>
    </main>
  </div>
</template>
