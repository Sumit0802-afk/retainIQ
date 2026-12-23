// Installs the website's packages when some are missing or old, such as after "git pull".
// Runs before "npm run dev" and from infra/start.ps1. Exits with 0 when all is well, 10 after installing, and 1 on failure.
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const read = (path) => JSON.parse(readFileSync(join(root, path), "utf8"));

function isInstalled([path, wanted]) {
  // The empty path is the project itself. Optional packages may belong to another system.
  if (!path || wanted.optional || wanted.devOptional || wanted.link) return true;
  const file = `${path}/package.json`;
  return existsSync(join(root, file)) && read(file).version === wanted.version;
}

const missing = Object.entries(read("package-lock.json").packages).filter((entry) => !isInstalled(entry));
if (missing.length === 0) process.exit(0);

console.log(`Installing new website packages (${missing.length}). This happens only after an update.`);
// --no-save leaves package-lock.json as it is in git, so the next "git pull" works.
const { status } = spawnSync("npm install --no-save --no-audit --no-fund --loglevel=error", { cwd: root, stdio: "inherit", shell: true });
if (status !== 0) {
  console.error("The website packages could not be installed. Check your internet connection, then try again.");
  process.exit(1);
}
// npm reads 10 as a failure, so "npm run dev" asks for a plain 0.
process.exit(process.argv.includes("--report") ? 10 : 0);
