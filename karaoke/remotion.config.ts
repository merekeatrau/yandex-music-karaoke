import fs from "node:fs";
import path from "node:path";
import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);

// Headless Chrome crashes when its own path contains Cyrillic (e.g. a project in "~/Desktop/караоке").
// scripts/setup.py keeps a copy of the browser in an ASCII path and writes that path to .tools/browser.txt.
const note = path.resolve(process.cwd(), "../.tools/browser.txt");
const browser = fs.existsSync(note) ? fs.readFileSync(note, "utf-8").trim() : "";
if (browser && fs.existsSync(browser)) {
  Config.setBrowserExecutable(browser);
}
