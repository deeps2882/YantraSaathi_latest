// Run from the unpacked project root: node setup-mobile.mjs
// Requires Node/npm and Internet on YOUR development computer.
// This creates an official current Expo blank project, then applies our source overlay.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const root = path.dirname(fileURLToPath(import.meta.url));
const mobile = path.join(root, 'mobile');
if (fs.existsSync(path.join(mobile, 'package.json'))) {
  console.error('mobile/package.json already exists. Setup will not overwrite an initialized project.');
  process.exit(1);
}
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'ys-expo-'));
const scaffold = path.join(temp, 'yantrasaathi');
function run(command, args, cwd) {
  // On Windows npm/npx are .cmd files, so a shell is needed. No user input is interpolated.
  const result = spawnSync(command, args, {
    cwd, stdio: 'inherit', shell: process.platform === 'win32',
    env: { ...process.env, CI: '1' }
  });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`${command} exited with ${result.status}`);
}
function copyMissing(source, destination) {
  fs.mkdirSync(destination, { recursive: true });
  for (const entry of fs.readdirSync(source, { withFileTypes: true })) {
    if (entry.name === '.git' || entry.name === 'node_modules') continue;
    const src = path.join(source, entry.name);
    const dst = path.join(destination, entry.name);
    if (entry.isDirectory()) copyMissing(src, dst);
    else if (!fs.existsSync(dst)) fs.copyFileSync(src, dst);
  }
}
try {
  run('npx', ['--yes', 'create-expo-app@latest', scaffold, '--template', 'blank', '--no-install', '--yes'], root);
  copyMissing(scaffold, mobile);
  // app.config.js is the source of truth; avoid a conflicting generated app.json.
  const generatedConfig = path.join(mobile, 'app.json');
  if (fs.existsSync(generatedConfig)) fs.unlinkSync(generatedConfig);
  run('npm', ['install'], mobile);
  run('npx', ['expo', 'install', 'expo-location', 'expo-secure-store'], mobile);
  console.log('\nSetup complete. Copy mobile/.env.example to mobile/.env and configure the API URL.');
  console.log('Next: cd mobile && npx expo-doctor && npx expo start');
  console.log('Commit package.json and package-lock.json after dependency validation.');
} catch (error) {
  console.error(`Setup failed: ${error.message}`);
  console.error(`Temporary scaffold retained at: ${scaffold}`);
  process.exitCode = 1;
} finally {
  if (!process.exitCode) fs.rmSync(temp, { recursive: true, force: true });
}
