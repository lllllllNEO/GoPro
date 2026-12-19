const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const { spawnSync } = require("node:child_process");
const { pipeline } = require("node:stream/promises");

module.exports = async function bootstrap(branch, releaseTerminal) {
  if (!["develop", "master"].includes(branch)) throw Error("Unknown branch");
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), "gopro-"));
  try {
    const tar = process.platform === "win32"
      ? path.join(process.env.SystemRoot, "System32", "tar.exe") : "tar";
    if (spawnSync(tar, ["--version"], { cwd: temp }).status !== 0)
      throw Error("Developer mode requires tar.");
    const archive = path.join(temp, "source.tar.gz");
    const url = "https://codeload.github.com/lllllllNEO/GoPro/tar.gz/refs/heads/" + branch;
    const response = await fetch(url, { redirect: "error", signal: AbortSignal.timeout(45000) });
    if (!response.ok) throw Error("GitHub HTTP " + response.status);
    await pipeline(response.body, fs.createWriteStream(archive));
    const result = spawnSync(tar, ["-xzf", archive], { cwd: temp, timeout: 30000 });
    if (result.status !== 0) throw Error("Could not extract GitHub archive.");
    const entry = path.join(temp, "GoPro-" + branch, "bin", "gopro.js");
    if (!fs.existsSync(entry)) throw Error("Branch has no GoPro CLI");
    releaseTerminal();
    const child = spawnSync(process.execPath, [entry], {
      stdio: "inherit",
      env: { ...process.env, GOPRO_BOOTSTRAP_BRANCH: branch }
    });
    if (child.error) throw child.error;
    return child.status ?? 1;
  } finally {
    fs.rmSync(temp, { recursive: true, force: true, maxRetries: 3 });
  }
};
