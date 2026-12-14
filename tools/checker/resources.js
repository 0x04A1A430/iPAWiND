const fs = require("fs");
const os = require("os");
const path = require("path");
const https = require("https");
const { execFileSync } = require("child_process");

// Apple's WWDR intermediate certificates. The first one (A) lives under a
// different path on Apple's site than G2..G6; the query string avoids the 401
// returned for the bare developer.apple.com URL by some edge nodes.
const CERT_BASE_URLS = {
  AppleWWDRCA: "https://developer.apple.com/certificationauthority/AppleWWDRCA.cer?x=1",
};
const certs = ["AppleWWDRCA", "AppleWWDRCAG2", "AppleWWDRCAG3", "AppleWWDRCAG4", "AppleWWDRCAG5", "AppleWWDRCAG6"];

const caDir = path.resolve(process.cwd(), "CA-PEM");

const download = (url, redirectsLeft = 5) =>
  new Promise((resolve, reject) => {
    const req = https.get(url, { headers: { "User-Agent": "Mozilla/5.0 (compatible; iPAWiND)" } }, (res) => {
      const { statusCode, headers } = res;
      if ([301, 302, 303, 307, 308].includes(statusCode) && headers.location && redirectsLeft > 0) {
        res.resume();
        const next = new URL(headers.location, url).toString();
        resolve(download(next, redirectsLeft - 1));
        return;
      }
      if (statusCode !== 200) {
        res.resume();
        reject(new Error(`GET ${url} returned HTTP ${statusCode}`));
        return;
      }
      const chunks = [];
      res.on("data", (chunk) => chunks.push(chunk));
      res.on("end", () => resolve(Buffer.concat(chunks)));
      res.on("error", reject);
    });
    req.setTimeout(30000, () => req.destroy(new Error(`GET ${url} timed out`)));
    req.on("error", reject);
  });

const certUrl = (name) =>
  CERT_BASE_URLS[name] || `https://www.apple.com/certificateauthority/${name}.cer`;

const fetchPem = async (name, tmpDir) => {
  console.log(`[*] Downloading '${name}.cer'...`);
  const der = await download(certUrl(name));
  if (der.length === 0) throw new Error(`${name}.cer: empty response`);

  const cerPath = path.join(tmpDir, `${name}.cer`);
  fs.writeFileSync(cerPath, der);
  try {
    execFileSync(process.execPath, [path.join(__dirname, "cer-to-pem.js"), cerPath], { stdio: "inherit" });
  } catch (err) {
    throw new Error(`${name}.cer: conversion failed (${err.message})`);
  }
  const pemPath = cerPath.replace(/\.cer$/, ".pem");
  const pem = fs.readFileSync(pemPath);
  if (!pem.toString("utf8").includes("-----BEGIN CERTIFICATE-----")) {
    throw new Error(`${name}.cer: converted output is not a PEM certificate`);
  }

  const dest = path.join(caDir, `${name}.pem`);
  const tmpDest = `${dest}.tmp`;
  fs.writeFileSync(tmpDest, pem);
  fs.renameSync(tmpDest, dest);
  console.log(`[+] '${name}.pem' saved (${pem.length} bytes)`);
};

const main = async () => {
  console.log("[*] Downloading Apple WWDR CA certificates...");
  fs.mkdirSync(caDir, { recursive: true });
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "ipawind-ca-"));
  try {
    const results = await Promise.allSettled(certs.map((name) => fetchPem(name, tmpDir)));
    const failures = results
      .map((r, i) => (r.status === "rejected" ? `${certs[i]}: ${r.reason.message}` : null))
      .filter(Boolean);
    if (failures.length > 0) {
      throw new Error(`failed to fetch ${failures.length}/${certs.length} CA certificate(s):\n  ${failures.join("\n  ")}`);
    }

    const pems = fs.readdirSync(caDir).filter((f) => f.endsWith(".pem"));
    const nonEmpty = pems.filter((f) => fs.statSync(path.join(caDir, f)).size > 0);
    if (nonEmpty.length < certs.length) {
      throw new Error(`expected ${certs.length} PEM files in ${caDir}, found ${nonEmpty.length}`);
    }
    console.log(`[+] CA-PEM ready: ${nonEmpty.length} certificates in ${caDir}`);
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
};

main().catch((err) => {
  console.error(`[!] ${err.message}`);
  console.error("[!] Run 'node resources.js' again; the checker needs all CA-PEM certificates.");
  process.exitCode = 1;
});