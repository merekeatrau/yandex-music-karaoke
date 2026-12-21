import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);

// Headless Chrome crashes when its own path contains Cyrillic (e.g. a project in "~/Desktop/караоке").
// setup.sh copies the browser to ~/remotion-browser (ASCII path); use it when present.
const browser = path.join(os.homedir(), "remotion-browser/chrome-headless-shell-mac-arm64/chrome-headless-shell");
if (fs.existsSync(browser)) {
  Config.setBrowserExecutable(browser);
}
