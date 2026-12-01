'use strict';

const fs = require('fs');
const path = require('path');

const { version } = require('../package.json');

const TEMPLATES_DIR = path.join(__dirname, '..', 'templates');

// Workspace-side bookkeeping for `shadow-dba harness update`.
const STATE_DIR = '.shadow-dba';
const STATE_FILE = path.join(STATE_DIR, 'state.json');
const BASE_DIR = path.join(STATE_DIR, 'base');
const BACKUP_DIR = path.join(STATE_DIR, 'backup');

// Top-level template files and where they land in the workspace. The leading
// dot of `.mcp.json` is restored here. `claude/` is walked separately.
const TOP_FILES = [
  { from: 'CLAUDE.md', to: 'CLAUDE.md' },
  { from: '.env.example', to: '.env.example' },
  { from: 'DOCS.html', to: 'DOCS.html' },
  { from: 'mcp.json', to: '.mcp.json' },
];

const IGNORED = new Set(['.DS_Store']);

// Copies kept under .shadow-dba/ (base snapshot, backups) must not look like
// live Claude Code config: a nested `.claude/` or `CLAUDE.md` can be picked up
// when Claude works with files in that folder. So they are stored renamed:
//   .claude/...  ->  claude/...        CLAUDE.md  ->  _CLAUDE.md
function storedRel(rel) {
  if (rel === 'CLAUDE.md') return '_CLAUDE.md';
  if (rel.startsWith('.claude/')) return rel.slice(1);
  return rel;
}

function workspaceRel(stored) {
  if (stored === '_CLAUDE.md') return 'CLAUDE.md';
  if (stored.startsWith('claude/')) return `.${stored}`;
  return stored; // also covers the old layout, stored under the real names
}

function basePath(target, rel) {
  return path.join(target, BASE_DIR, storedRel(rel));
}

// Read a file of the base snapshot; falls back to the pre-rename layout so a
// workspace made by an older version still gets a real 3-way merge.
function readBase(target, rel) {
  for (const file of [basePath(target, rel), path.join(target, BASE_DIR, rel)]) {
    if (fs.existsSync(file)) return fs.readFileSync(file);
  }
  return null;
}

// Rename `.claude/` and `CLAUDE.md` inside backups written by older versions.
function tidyBackups(target) {
  const root = path.join(target, BACKUP_DIR);
  if (!fs.existsSync(root)) return;
  for (const entry of fs.readdirSync(root, { withFileTypes: true })) {
    if (!entry.isDirectory()) continue;
    for (const rel of ['.claude', 'CLAUDE.md']) {
      const from = path.join(root, entry.name, rel);
      const to = path.join(root, entry.name, rel === 'CLAUDE.md' ? '_CLAUDE.md' : 'claude');
      if (fs.existsSync(from) && !fs.existsSync(to)) fs.renameSync(from, to);
    }
  }
}

function walk(dir, rel = '') {
  const out = [];
  for (const entry of fs.readdirSync(path.join(dir, rel), { withFileTypes: true })) {
    if (IGNORED.has(entry.name)) continue;
    const child = rel ? `${rel}/${entry.name}` : entry.name;
    if (entry.isDirectory()) out.push(...walk(dir, child));
    else if (entry.isFile()) out.push(child);
  }
  return out;
}

// Single source of truth for the template copy mapping: every file an engine
// ships, as { src: absolute template path, rel: workspace-relative posix path }.
// Used by both `writeWorkspace()` and `shadow-dba harness update`.
function shippedFiles(engine, templatesDir = TEMPLATES_DIR) {
  const root = path.join(templatesDir, engine);
  const files = TOP_FILES.map(({ from, to }) => ({ src: path.join(root, from), rel: to }));
  // templates/<engine>/claude -> <target>/.claude  (dot restored here)
  for (const rel of walk(path.join(root, 'claude'))) {
    files.push({ src: path.join(root, 'claude', rel), rel: `.claude/${rel}` });
  }
  return files;
}

// Snapshot the shipped files into <target>/.shadow-dba/base/ and record the
// engine + version. This is the "base" side of the 3-way merge on update.
// `kind` tells a workspace apart from a future app install (both use .shadow-dba/).
function saveBase(target, engine, files) {
  const base = path.join(target, BASE_DIR);
  fs.rmSync(base, { recursive: true, force: true });
  for (const f of files) {
    const dest = basePath(target, f.rel);
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.copyFileSync(f.src, dest);
  }
  tidyBackups(target);
  fs.writeFileSync(path.join(target, STATE_FILE), JSON.stringify({ kind: 'workspace', engine, version }, null, 2) + '\n');
}

function baseFiles(target) {
  const base = path.join(target, BASE_DIR);
  return fs.existsSync(base) ? [...new Set(walk(base).map(workspaceRel))] : [];
}

module.exports = {
  TEMPLATES_DIR,
  STATE_FILE,
  BASE_DIR,
  BACKUP_DIR,
  version,
  shippedFiles,
  saveBase,
  storedRel,
  basePath,
  readBase,
  baseFiles,
};
