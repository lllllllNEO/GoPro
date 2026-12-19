#!/usr/bin/env node

const readline = require("node:readline");
const fs = require("node:fs");
const { spawnSync } = require("node:child_process");
const path = require("node:path");
const { stdin, stdout } = process;
const { version } = require("../package.json");

const actions = ["Install", "Update", "Uninstall"];
const help = `Usage: gopro-framework [command]

Run without a command to open the interactive menu.
  install      Install GoPro Test
  update       Preview update
  uninstall    Preview removal
  --version    Show CLI version
  --help       Show this help`;

function finish(code = 0) {
  if (stdin.isRaw) stdin.setRawMode(false);
  stdout.write("", () => process.exit(code));
}

function dependencies() {
  const windows = process.platform === "win32";
  const npm = spawnSync(windows ? path.join(process.env.SystemRoot, "System32", "cmd.exe") : "npm",
    windows ? ["/d", "/c", "npm.cmd --version"] : ["--version"],
    { cwd: path.dirname(process.execPath), encoding: "utf8", timeout: 5000, windowsHide: true });
  const npmVersion = npm.stdout?.trim();
  return {
    node: Number(process.versions.node.split(".")[0]) >= 22,
    npm: npm.status === 0 && /^\d+\.\d+\.\d+/.test(npmVersion) ? npmVersion : null
  };
}

function install(directory, environments) {
  const targets = environments.map(env =>
    path.resolve(directory, env.skillsPath, "gopro-test", "SKILL.md"));
  for (const target of targets) {
    if (fs.existsSync(target)) throw Error("Already exists: " + target);
  }
  const content = fs.readFileSync(path.join(__dirname, "../skills/gopro-test/SKILL.md"), "utf8");
  if (!/^---\r?\nname: gopro-test\r?\n/.test(content)) throw Error("Invalid GoPro Test file");
  for (const target of targets) {
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, content, { flag: "wx" });
  }
  for (const target of targets) {
    if (fs.readFileSync(target, "utf8") !== content) throw Error("Verification failed: " + target);
  }
  return targets;
}

function menu(initial = "Install") {
  const envs = require("../config/environments.json").filter(env => env.enabled);
  const selected = new Set(envs.slice(0, 1));
  let deps = dependencies();
  let action = initial, branch = "", directory = process.cwd();
  let draft = null, focus = "action", message = "", busy = false, confirm = false;
  let rows, shortcutUntil = 0, pendingBranch = false;
  const source = process.env.GOPRO_BOOTSTRAP_BRANCH;
  function draw() {
    rows = [];
    const lines = ["GoPro Framework v" + version + (source ? " / " + source : ""), "", "Dependencies",
      "  Node.js   " + process.version + (deps.node ? "  OK" : "  Requires >=22"),
      "  npm       " + (deps.npm || "Unavailable (optional for local install)")];
    function row(id, label) {
      rows.push(id);
      lines.push((focus === id ? "> " : "  ") + label);
    }
    if (!deps.node || !deps.npm) row("deps", "Install Missing Dependencies");
    lines.push("");
    row("action", "Action       < " + action + " >");
    if (branch) row("branch", "Branch       < " + branch + " >  (Enter: load installer)");
    row("dir", "Directory    " + (draft !== null ? draft + "_" :
      directory === process.cwd() ? "< Current directory >" : directory));
    lines.push("", "Environments");
    for (const env of envs) row(env.id, (selected.has(env) ? "[x] " : "[ ] ") + env.name);
    lines.push("");
    row("start", branch ? "Load Branch Installer" : action === "Install" ? "Start Installation" +
      (!deps.node || !selected.size ? " (disabled)" : "") : "Preview " + action);
    row("exit", "Exit");
    lines.push("", draft !== null ? "Type path | Enter save | Esc cancel" :
      "Up/Down navigate | Left/Right change | Space select | Enter confirm", message);
    stdout.write("\x1b[H\x1b[2J" + lines.join("\n"));
  }

  function close() {
    stdin.off("keypress", keypress);
    stdout.off("resize", draw);
    stdout.write("\x1b[?1049l");
  }

  async function keypress(str, key) {
    if (!busy && key.ctrl && key.name === "c") { close(); return finish(130); }
    if (busy) return;
    const k = key.name;
    const enter = k === "return" || k === "enter";
    const change = k === "left" || k === "right";
    message = "";
    const shortcut = key.ctrl && k === "b" && Date.now() < shortcutUntil;
    shortcutUntil = 0;
    if (pendingBranch) {
      pendingBranch = false;
      if (k === "y" && !key.ctrl) {
        busy = true;
        message = "Downloading " + branch + " from GitHub...";
        draw();
        try {
          const status = await require("./bootstrap")(branch, () => {
            close();
            stdin.setRawMode(false);
            stdin.pause();
          });
          return finish(status);
        } catch (error) {
          busy = false;
          message = error.message;
          if (!stdin.isRaw) {
            stdin.setRawMode(true);
            stdin.resume();
            return menuScreen();
          }
        }
      }
    } else if (confirm) {
      confirm = false;
      if (k === "y") {
        close();
        stdin.setRawMode(false);
        stdin.pause();
        const result = spawnSync(path.join(process.env.LOCALAPPDATA, "Microsoft", "WindowsApps", "winget.exe"), ["install", "--id", "OpenJS.NodeJS.LTS", "--exact", "--source", "winget"], { stdio: "inherit" });
        stdin.setRawMode(true);
        stdin.resume();
        deps = dependencies();
        focus = "action";
        message = result.status === 0 ? "Restart Terminal to use the new Node.js." :
          "Setup failed. Install Node.js LTS from nodejs.org and restart Terminal.";
        return menuScreen();
      }
    } else if (draft !== null) {
      if (k === "escape") draft = null;
      else if (enter) {
        const value = draft.trim().replace(/^"(.*)"$/, "$1");
        if (!value.trim()) message = "Enter a directory.";
        else { directory = path.resolve(value); draft = null; }
      } else if (k === "backspace") draft = Array.from(draft).slice(0, -1).join("");
      else if (str && !key.ctrl && !key.meta && !/[\x00-\x1f\x7f]/.test(str)) draft += str;
    } else if (k === "escape" || (enter && focus === "exit")) {
      close(); return finish();
    } else if (!source && key.ctrl && k === "g") {
      shortcutUntil = Date.now() + 2000;
    } else if (!source && shortcut) {
      branch = branch ? "" : "develop";
      focus = branch ? "branch" : "action";
    } else if (k === "up" || k === "down") {
      focus = rows[(rows.indexOf(focus) + (k === "up" ? -1 : 1) + rows.length) % rows.length];
    } else if (focus === "action" && change) {
      action = actions[(actions.indexOf(action) + (k === "left" ? 2 : 1)) % 3];
    } else if (focus === "branch" && change) {
      branch = branch === "develop" ? "master" : "develop";
    } else if (branch && enter && (focus === "branch" || focus === "start")) {
      pendingBranch = true;
      message = "Run GitHub " + branch + " code and reopen its menu? [y/N]";
    } else if (focus === "dir" && (change || enter)) {
      if (k === "left") directory = process.cwd();
      else draft = "";
    } else if (focus === "deps" && enter) {
      if (process.platform === "win32") {
        confirm = true;
        message = "Install Node.js LTS including npm with winget? [y/N]";
      } else message = "Install Node.js LTS from nodejs.org and restart.";
    } else if (focus === "start" && enter) {
      if (action !== "Install") message = action + " preview only. No changes made.";
      else if (!deps.node) message = "Node.js >=22 required.";
      else if (!selected.size) message = "Select at least one environment.";
      else {
        busy = true;
        message = "Installing GoPro Test...";
        draw();
        try {
          const targets = install(directory, [...selected]);
          close();
          console.log("Installed GoPro Test\n" + targets.join("\n"));
          return finish();
        } catch (error) { message = error.message; }
        finally { busy = false; }
      }
    } else if (k === "space" || enter) {
      const env = envs.find(item => item.id === focus);
      if (env) selected.has(env) ? selected.delete(env) : selected.add(env);
    }
    draw();
  }

  function menuScreen() {
    stdout.write("\x1b[?1049h");
    stdin.on("keypress", keypress);
    stdout.on("resize", draw);
    draw();
  }
  readline.emitKeypressEvents(stdin);
  stdin.setRawMode(true);
  menuScreen();
  stdin.resume();
}
const args = process.argv.slice(2);
const command = args[0];
const action = actions.find(label => label.toLowerCase() === command);

if (!args.length) {
  if (stdin.isTTY && stdout.isTTY) {
    menu();
  }
  else console.log(help);
} else if (args.length !== 1) {
  console.error("Expected one command.\n" + help);
  process.exitCode = 1;
} else if (action) {
  if (stdin.isTTY && stdout.isTTY) menu(action);
  else console.log(action + " selected (demo only). No changes made.");
} else if (command === "--version") {
  console.log(version);
} else if (command === "--help") {
  console.log(help);
} else {
  console.error(`Unknown command: ${command}\n${help}`);
  process.exitCode = 1;
}
