#!/usr/bin/env node

const readline = require("node:readline");
const { PassThrough } = require("node:stream");
const path = require("node:path");
const { stdin, stdout } = process;
const { version } = require("../package.json");

const actions = ["Install", "Update", "Uninstall"];
const help = `Usage: gopro-framework [command]

Run without a command to open the interactive menu.
  install      Preview installation
  update       Preview update
  uninstall    Preview removal
  --version    Show CLI version
  --help       Show this help`;

function finish(code = 0) {
  if (stdin.isRaw) stdin.setRawMode(false);
  stdout.write("", () => process.exit(code));
}

function chooseEnvironments(directory) {
  const environments = require("../config/environments.json").filter(env => env.enabled === true);
  if (!environments.length) {
    console.error("No environments enabled in config/environments.json");
    return finish(1);
  }
  console.log("Selected directory:", path.resolve(directory));
  select("Which AI environments do you use?\nSpace to select, Enter to confirm at least one.",
    environments.map(env => env.name), indices => {
      for (const index of indices) {
        const env = environments[index];
        console.log(env.name, "->", path.resolve(directory, env.skillsPath));
      }
      console.log("Preview only. No changes made.");
      finish();
    }, true);
}

function askDirectory() {
  // Keep the Windows terminal in raw mode while readline edits the path.
  const stream = new PassThrough();
  const input = readline.createInterface({ input: stream, output: stdout, terminal: true });
  stdin.pipe(stream);
  input.on("close", finish);
  input.on("SIGINT", () => input.close());
  function ask() {
    input.question("? Enter directory path: ", answer => {
      const directory = answer.trim().replace(/^"(.*)"$/, "$1");
      if (!directory.trim()) return ask();
      input.removeListener("close", finish);
      stdin.unpipe(stream);
      input.close();
      chooseEnvironments(directory);
    });
  }
  ask();
}

function preview(action) {
  if (action === "Install" && stdin.isTTY && stdout.isTTY) {
    return select("Where would you like to install GoPro?",
      ["Current directory", "Custom directory"], choice => {
        if (choice === "Current directory") return chooseEnvironments(process.cwd());
        askDirectory();
      });
  }
  console.log(`${action} selected (demo only). No changes made.`);
  finish();
}

function select(question, options, onSelect, multiple = false) {
  const selected = new Set();
  let index = 0;
  console.log(`? ${question}\n`);

  function draw() {
    stdout.write(options.map((label, i) => {
      const box = multiple ? (selected.has(i) ? "[x] " : "[ ] ") : "";
      return `${i === index ? "❯" : " "} ${box}${label}`;
    }).join("\n"));
  }

  function onKey(_, key) {
    const cancel = key.name === "escape" || (key.ctrl && key.name === "c");
    if (cancel || key.name === "return" || key.name === "enter") {
      if (!cancel && multiple && !selected.size) return;
      stdin.off("keypress", onKey);
      console.log();
      if (cancel || (!multiple && options[index] === "Exit")) return finish();
      return onSelect(multiple ? [...selected] : options[index]);
    }
    if (multiple && key.name === "space") {
      if (selected.has(index)) selected.delete(index);
      else selected.add(index);
    } else if (key.name === "up" || key.name === "down") {
      const delta = key.name === "up" ? -1 : 1;
      index = (index + delta + options.length) % options.length;
    } else return;
    readline.cursorTo(stdout, 0);
    readline.moveCursor(stdout, 0, 1 - options.length);
    draw();
  }

  draw();
  readline.emitKeypressEvents(stdin);
  if (!stdin.isRaw) stdin.setRawMode(true);
  stdin.on("keypress", onKey);
  stdin.resume();
}

const args = process.argv.slice(2);
const command = args[0];
const action = actions.find(label => label.toLowerCase() === command);

if (!args.length) {
  if (stdin.isTTY && stdout.isTTY) {
    console.log("Welcome to GoPro Framework\n");
    select("What would you like to do?", [...actions, "Exit"], preview);
  }
  else console.log(help);
} else if (args.length !== 1) {
  console.error("Expected one command.\n" + help);
  process.exitCode = 1;
} else if (action) {
  preview(action);
} else if (command === "--version") {
  console.log(version);
} else if (command === "--help") {
  console.log(help);
} else {
  console.error(`Unknown command: ${command}\n${help}`);
  process.exitCode = 1;
}
