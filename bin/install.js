const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

function run(cmd, args, cwd, timeout = 60000) {
  const result = spawnSync(cmd, args, {
    cwd, encoding: "utf8", windowsHide: true, timeout,
    env: { ...process.env, PYTHONUTF8: "1", PYTHONDONTWRITEBYTECODE: "1" }
  });
  if (result.error || result.status !== 0)
    throw Error(result.error?.message || result.stderr?.trim() || cmd + " failed");
  return result.stdout.trim();
}

function runtime() {
  try {
    const cwd = path.dirname(process.execPath);
    const uv = run("uv", ["--version"], cwd, 5000);
    const python = run("uv", ["python", "find", "--offline", "--no-cache", "--no-config", ">=3.11"], cwd, 10000);
    return { uv: uv.split(" (")[0], python, version: run(python, ["-I", "--version"], cwd, 5000) };
  } catch (err) {
    return { error: "Requires uv and Python >=3.11. " + err.message };
  }
}

function prepareWheels(stage, python) {
  const wheels = path.join(stage, "_gopro", "wheels");
  const requirements = ["jinja2>=3.1", "pyyaml>=6.0.2,<7", "tiktoken"];
  const local = process.env.GOPRO_WHEELS;
  fs.mkdirSync(wheels, { recursive: true });
  const args = ["download", "--only-binary=:all:", "--dest", wheels, "--disable-pip-version-check",
    "--retries", "1", "--timeout", "20"];

  try {
    if (local) {
      for (const entry of fs.readdirSync(local, {withFileTypes: true})) {
        if (entry.isFile() && entry.name.endsWith(".whl"))
          fs.copyFileSync(path.join(local, entry.name), path.join(wheels, entry.name));
      }
    } else {
      const hasPip = spawnSync(python, ["-I", "-m", "pip", "--version"], {cwd: stage, windowsHide: true}).status === 0;
      const prefix = hasPip ? ["-I", "-m", "pip"] :
        ["run", "--no-project", "--no-config", "--python", python, "--with", "pip", "python", "-I", "-m", "pip"];
      run(hasPip ? python : "uv", [...prefix, ...args, ...requirements], stage, 180000);
    }
    run("uv", ["run", "--offline", "--no-index", "--no-cache", "--no-project", "--python", python,
      "--find-links", wheels, ...requirements.flatMap(r => ["--with", r]),
      "python", "-I", "-c", "import yaml, jinja2, tiktoken"], stage);
    const tokenDir = path.join(wheels, "token-data");
    const key = "9b5ad71b2ce5302211f9c61530b329a4922fc6a4";
    try {
      fs.mkdirSync(tokenDir);
      if (local) {
        fs.copyFileSync(path.join(local, "token-data", key), path.join(tokenDir, key));
      } else {
        run("uv", ["run", "--no-cache", "--offline", "--no-index", "--find-links", wheels,
          "--python", python, "--with", "tiktoken", "python", "-I", "-c",
          "import sys,os,tiktoken;os.environ['TIKTOKEN_CACHE_DIR']=sys.argv[1];tiktoken.get_encoding('cl100k_base')",
          tokenDir], stage, 30000);
      }
      const hash = require("node:crypto").createHash("sha256").update(fs.readFileSync(path.join(tokenDir, key))).digest("hex");
      if (hash !== "223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7")
        throw Error("Invalid token data");
    } catch (error) {
      fs.rmSync(tokenDir, { recursive: true, force: true });
      return "Exact token counting unavailable offline. Toolsmith may use estimates.";
    }
  } catch (err) {
    throw Error("Python packages unavailable. Check PyPI access or set GOPRO_WHEELS to a local wheel folder. " + err.message);
  }
}

function folders(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).filter(e => e.isDirectory()).map(e => e.name);
}

function install(directory, environments, deps = runtime()) {
  if (!deps.python) throw Error(deps.error);
  if (!environments.length) throw Error("Select an environment.");
  const source = path.join(__dirname, "../framework/skills");
  const modules = ["core-tools", "creative", "founder", "method", "toolsmith"];
  const skills = new Map();
  for (const group of modules) {
    const folder = path.join(source, group);
    for (const name of folders(folder)) {
      const skill = path.join(folder, name);
      if (skills.has(name) || !fs.existsSync(path.join(skill, "SKILL.md")))
        throw Error("Invalid bundled skill: " + name);
      skills.set(name, skill);
    }
  }
  if (skills.size !== 31) throw Error("Incomplete framework bundle.");
  const roots = environments.map(e => path.normalize(e.skillsPath).replace(/[\\/]$/, ""));
  const project = path.resolve(directory);
  if (!path.basename(project)) throw Error("Choose a project folder.");
  fs.mkdirSync(project, { recursive: true });
  const stat = p => fs.lstatSync(p, { throwIfNoEntry: false });
  for (const root of [...roots, "_gopro", "_gopro-output"]) {
    let current = project;
    for (const part of root.split(path.sep)) {
      if (!part || part === "..") throw Error("Invalid skills path");
      current = path.join(current, part);
      const entry = stat(current);
      if (entry && (!entry.isDirectory() || root.startsWith("_gopro")))
        throw Error("Existing or linked destination: " + current);
    }
    if (roots.includes(root)) for (const name of skills.keys()) {
      const target = path.join(current, name);
      if (stat(target)) throw Error("Already exists: " + target);
    }
  }

  const temp = fs.mkdtempSync(path.join(project, ".gopro-"));
  const stage = path.join(temp, path.basename(project));
  const created = [];
  try {
    const primary = path.join(stage, roots[0]);
    fs.mkdirSync(primary, { recursive: true });
    for (const [name, src] of skills) fs.cpSync(src, path.join(primary, name), { recursive: true });
    const core = path.join(primary, "gopro");
    const setup = (...args) => JSON.parse(run(deps.python, [
      "-B", "-E", "-X", "utf8", path.join(core, "scripts/setup.py"),
      "--project-root", stage, "--skill", core, "--root", primary, ...args
    ], stage));
    const questions = setup("--list-config-questions");
    const answers = path.join(temp, "defaults.toml");
    const lines = [];
    for (const group of modules) {
      lines.push("[modules." + group + "]");
      for (const q of questions.filter(q => q.module === group)) {
        if (typeof q.default !== "string") throw Error("Missing default: " + q.key);
        lines.push(JSON.stringify(q.key) + " = " + JSON.stringify(q.default));
      }
    }
    fs.writeFileSync(answers, lines.join("\n") + "\n", { flag: "wx" });
    setup("--module-answers", answers);
    const warning = prepareWheels(stage, deps.python);
    const notices = path.join(stage, "_gopro", "licenses", "cli");
    fs.mkdirSync(notices, { recursive: true });
    fs.copyFileSync(path.join(__dirname, "../LICENSE"), path.join(notices, "LICENSE"), fs.constants.COPYFILE_EXCL);
    const status = setup("--status");
    if (status.shared_scripts !== "current" || !modules.every(m => status.scopes.project.includes(m)))
      throw Error("Framework setup verification failed.");

    function publish(src, dest, shared = false) {
      const info = fs.lstatSync(src);
      if (info.isDirectory()) {
        if (shared && stat(dest)) {
          if (!stat(dest).isDirectory()) throw Error("Unsafe destination: " + dest);
        } else {
          fs.mkdirSync(dest);
          created.push([dest, true]);
        }
        for (const child of fs.readdirSync(src)) publish(path.join(src, child), path.join(dest, child));
      } else if (info.isFile()) {
        fs.copyFileSync(src, dest, fs.constants.COPYFILE_EXCL);
        created.push([dest, false]);
        if (!fs.readFileSync(src).equals(fs.readFileSync(dest))) throw Error("Copy failed: " + dest);
      } else throw Error("Unexpected link: " + src);
    }
    for (const root of roots) {
      const dest = path.join(project, root);
      const parent = path.dirname(dest);
      if (!stat(parent)) {
        fs.mkdirSync(parent);
        created.push([parent, true]);
      }
      publish(primary, dest, true);
    }
    for (const name of ["_gopro", "_gopro-output"])
      publish(path.join(stage, name), path.join(project, name));
    for (const root of roots) {
      const folder = path.join(project, root);
      const installed = path.join(folder, "gopro");
      const check = JSON.parse(run(deps.python, [
        "-B", "-E", "-X", "utf8", path.join(installed, "scripts/setup.py"),
        "--project-root", project, "--skill", installed, "--root", folder, "--status"
      ], project));
      if (check.shared_scripts !== "current" || !modules.every(m => check.scopes.project.includes(m)))
        throw Error("Installed framework verification failed: " + folder);
    }
    const targets = roots.map(root => path.join(project, root));
    if (warning) targets.warning = warning;
    return targets;
  } catch (err) {
    for (const [file, dir] of created.reverse()) {
      try { if (dir) fs.rmdirSync(file); else fs.unlinkSync(file); }
      catch { err.message += "\nCheck partial install: " + file; }
    }
    throw err;
  } finally {
    fs.rmSync(temp, { recursive: true, force: true });
  }
}

module.exports = { install, runtime };

