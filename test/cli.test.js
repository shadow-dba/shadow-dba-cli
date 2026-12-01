'use strict';

const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');

const { route } = require('../src/cli');
const { parseArgs, writeWorkspace } = require('../src/scaffold');
const { findWorkspace } = require('../src/update');
const { STATE_FILE } = require('../src/manifest');

test('harness [update] and the short aliases route to the same commands', () => {
  assert.deepStrictEqual(route(['harness', '--name', 'x']), { cmd: 'init', args: ['--name', 'x'] });
  assert.deepStrictEqual(route(['harness']), { cmd: 'init', args: [] });
  assert.deepStrictEqual(route(['--name', 'x']), { cmd: 'init', args: ['--name', 'x'] });
  assert.deepStrictEqual(route([]), { cmd: 'init', args: [] });
  assert.deepStrictEqual(route(['harness', 'update', '-y']), { cmd: 'update', args: ['-y'] });
  assert.deepStrictEqual(route(['update', '-y']), { cmd: 'update', args: ['-y'] });
  assert.strictEqual(route(['--help']).cmd, 'help');
  assert.deepStrictEqual(route(['harness', '--help']), { cmd: 'init', args: ['--help'] });
  assert.throws(() => route(['harness', 'nope']), /Unknown command/);
  assert.throws(() => route(['workspace', 'init']), /Unknown command/);
  assert.throws(() => route(['app']), /Unknown command/);
  assert.throws(() => route(['agent']), /Unknown command/);
});

test('--engine accepts mssql only for now', () => {
  assert.strictEqual(parseArgs([]).engine, 'mssql');
  assert.strictEqual(parseArgs([]).name, 'mssql-shadow-dba');
  assert.strictEqual(parseArgs(['--engine', 'mssql']).engine, 'mssql');
  assert.throws(() => parseArgs(['--engine', 'postgres']), /coming soon/);
  assert.throws(() => parseArgs(['--engine', 'oracle']), /Unknown engine/);
  assert.throws(() => parseArgs(['--engine']), /requires an engine/);
  assert.throws(() => parseArgs(['init']), /Unknown option/);
});

test('state.json records kind and engine; old provider files still load', () => {
  const ws = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'shadow-dba-cli-')), 'ws');
  writeWorkspace(ws, 'mssql');
  const stateFile = path.join(ws, STATE_FILE);
  const state = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
  assert.strictEqual(state.kind, 'workspace');
  assert.strictEqual(state.engine, 'mssql');
  assert.strictEqual(state.provider, undefined);
  assert.strictEqual(findWorkspace(ws).engine, 'mssql');

  fs.writeFileSync(stateFile, JSON.stringify({ provider: 'mssql', version: '1.0.0' }));
  assert.strictEqual(findWorkspace(ws).engine, 'mssql');

  fs.writeFileSync(stateFile, JSON.stringify({ kind: 'app', engine: 'mssql', version: '0.1.0' }));
  assert.throws(() => findWorkspace(ws), /not a workspace/);
});

test('writeWorkspace creates a tracked servers/ (no scripts/), and ships the plan parser', () => {
  const ws = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'shadow-dba-cli-')), 'ws');
  writeWorkspace(ws, 'mssql');
  assert.ok(!fs.existsSync(path.join(ws, 'scripts')));
  assert.ok(fs.statSync(path.join(ws, 'servers')).isDirectory());
  const ignored = fs.readFileSync(path.join(ws, '.gitignore'), 'utf8').split('\n');
  assert.ok(ignored.includes('.env'));
  assert.ok(!ignored.includes('servers/'));
  const skills = path.join(ws, '.claude', 'skills');
  for (const f of [
    'exec-plan-analysis/SKILL.md',
    'exec-plan-analysis/scripts/plan_summary.py',
    'report-builder/SKILL.md',
    'report-builder/template.html',
    'report-builder/scripts/build_report.py',
    'performance-triage/SKILL.md',
  ]) {
    assert.ok(fs.existsSync(path.join(skills, f)), f);
  }
  // every skill that writes a report ships its own section list
  for (const s of ['exec-plan-analysis', 'performance-audit', 'instance-risk-audit', 'backup-audit', 'index-tuning', 'schema-review']) {
    assert.ok(fs.existsSync(path.join(skills, s, 'REPORT.md')), s);
  }
});
