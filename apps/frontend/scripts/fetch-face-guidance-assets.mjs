#!/usr/bin/env node
/**
 * Downloads the MediaPipe face detector model and copies the self-hosted WASM
 * runtime into public/mediapipe so the intranet deployment never calls a CDN.
 *
 * Run once for local development, and at Docker/CI build time:
 *   npm run face:assets
 */
import { createHash } from "node:crypto";
import { copyFile, mkdir, readFile, rename, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const packageDir = join(root, "node_modules", "@mediapipe", "tasks-vision");
const sourceWasmDir = join(packageDir, "wasm");
const targetWasmDir = join(root, "public", "mediapipe", "wasm");
const targetModelDir = join(root, "public", "mediapipe", "models");

const MODEL_NAME = "blaze_face_short_range.tflite";
const MODEL_URL =
  "https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.tflite";
// Pinned checksum of the float16 BlazeFace short-range model (about 224 KB).
const MODEL_SHA256 =
  "b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f";
// forVisionTasks() uses the classic (non-module) WASM build by default.
const WASM_FILES = ["vision_wasm_internal.js", "vision_wasm_internal.wasm"];

const force = process.argv.includes("--force");

function digest(buffer) {
  return createHash("sha256").update(buffer).digest("hex");
}

async function readFileIfPresent(path) {
  try {
    return await readFile(path);
  } catch {
    return null;
  }
}

async function ensureWasm() {
  await mkdir(targetWasmDir, { recursive: true });
  for (const name of WASM_FILES) {
    const source = join(sourceWasmDir, name);
    const sourceBytes = await readFileIfPresent(source);
    if (!sourceBytes) {
      throw new Error(
        `MediaPipe WASM file not found: ${source}. Run "npm ci" first.`,
      );
    }
    await copyFile(source, join(targetWasmDir, name));
    console.log(`• wasm ${name} (${(sourceBytes.length / 1024).toFixed(0)} KB)`);
  }
}

async function ensureModel() {
  await mkdir(targetModelDir, { recursive: true });
  const target = join(targetModelDir, MODEL_NAME);
  const current = force ? null : await readFileIfPresent(target);
  if (current && digest(current) === MODEL_SHA256) {
    console.log(`• model ${MODEL_NAME} sudah tersedia`);
    return;
  }

  console.log(`• mengunduh ${MODEL_NAME}...`);
  const response = await fetch(MODEL_URL);
  if (!response.ok) {
    throw new Error(
      `Gagal mengunduh model face detector (${response.status} ${response.statusText})`,
    );
  }
  const bytes = Buffer.from(await response.arrayBuffer());
  const checksum = digest(bytes);
  if (checksum !== MODEL_SHA256) {
    throw new Error(
      `Checksum model tidak sesuai. Diharapkan ${MODEL_SHA256}, diterima ${checksum}.`,
    );
  }
  const temporary = `${target}.tmp`;
  await writeFile(temporary, bytes);
  await rename(temporary, target);
  console.log(`• model ${MODEL_NAME} (${(bytes.length / 1024).toFixed(0)} KB)`);
}

try {
  await ensureWasm();
  await ensureModel();
  console.log("Aset panduan wajah siap di public/mediapipe/.");
} catch (error) {
  console.error(`\nGagal menyiapkan aset panduan wajah: ${error.message}`);
  process.exitCode = 1;
}
