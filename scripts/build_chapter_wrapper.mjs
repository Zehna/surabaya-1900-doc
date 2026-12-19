#!/usr/bin/env node
/**
 * Builds a clean standalone HyperFrames project directory for one chapter
 * under out/chapters/<chapter_id>/ with symlinks to shared assets & components,
 * injecting student_npm cleanly so GitHub Actions renders all 9 workers independently.
 */
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";

const chapterId = process.argv[2];
const studentNpm = process.argv[3] || "NPM: [ISI NPM ASLI]";
if (!chapterId) {
  console.error("Usage: node scripts/build_chapter_wrapper.mjs <chapter_id> [student_npm]");
  process.exit(1);
}

const root = process.cwd();
const chaptersMeta = JSON.parse(fs.readFileSync(path.join(root, "timeline/chapters.json"), "utf8"));
const ch = chaptersMeta.chapters.find((c) => c.id === chapterId);
if (!ch) {
  console.error("Unknown chapter:", chapterId);
  process.exit(1);
}

const tplPath = path.join(root, "compositions", `${chapterId}.html`);
let tpl = fs.readFileSync(tplPath, "utf8");
// Strip outer <template>...</template>
tpl = tpl.replace(/^\s*<template>\s*/i, "").replace(/\s*<\/template>\s*$/i, "");

// Extract <style>...</style> and remaining body content
const styleMatch = tpl.match(/<style[^>]*>([\s\S]*?)<\/style>/i);
const styleContent = styleMatch ? styleMatch[1] : "";
const bodyContent = styleMatch ? tpl.replace(styleMatch[0], "") : tpl;

// Inject student_npm into any data-var-text="student_npm" placeholder safely
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const patchedBody = bodyContent.replace(
  /(data-var-text="student_npm"[^>]*>)[^<]*/g,
  `$1${esc(studentNpm)}`
);

const outDir = path.join(root, "out", "chapters", chapterId);
fs.rmSync(outDir, { recursive: true, force: true });
fs.mkdirSync(outDir, { recursive: true });

// Hardlink-copy shared assets & components (zero extra disk, avoids symlink boundary issues)
execFileSync("cp", ["-al", path.join(root, "assets"), path.join(outDir, "assets")]);
execFileSync("cp", ["-al", path.join(root, "components"), path.join(outDir, "components")]);

const html = `<!DOCTYPE html>
<html lang="id">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080, initial-scale=1.0" />
    <title>${esc(ch.id)} — Surabaya 1900-an</title>
    <link rel="stylesheet" href="assets/fonts/fonts.css" />
    <link rel="stylesheet" href="components/vox-museum.css" />
    <script>window.__timelines = window.__timelines || {};</script>
    <script src="assets/vendor/gsap.min.js"></script>
    <script src="components/vox-museum.js"></script>
    <style>
      ${styleContent}
    </style>
  </head>
  <body>
    ${patchedBody}
  </body>
</html>
`;

fs.writeFileSync(path.join(outDir, "index.html"), html, "utf8");
console.log(`[OK] Standalone chapter built -> out/chapters/${chapterId}/index.html (${ch.duration}s)`);
