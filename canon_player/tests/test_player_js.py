import json
from pathlib import Path
import shutil
import subprocess
import unittest


NODE = shutil.which("node")
PLAYER = Path(__file__).resolve().parents[1] / "static" / "player.js"


@unittest.skipUnless(NODE, "Node.js is needed for the browser-independent timing checks")
class PlayerJavaScriptTest(unittest.TestCase):
    def run_script(self, source):
        return subprocess.run(
            [NODE, "-e", source], check=True, text=True, capture_output=True
        ).stdout

    def test_syntax(self):
        subprocess.run([NODE, "--check", str(PLAYER)], check=True, capture_output=True)

    def test_timing_and_formatting_functions(self):
        script = PLAYER.read_text(encoding="utf-8")
        checks = r'''
const assert = require('assert');
const sections = [{start_s: 0}, {start_s: 0.5}, {start_s: 0.8}];
const events = [{time_s: 0}, {time_s: 0.5}, {time_s: 0.5}, {time_s: 0.75}];
assert.strictEqual(api.latestIndex(sections, 0, 'start_s'), 0);
assert.strictEqual(api.latestIndex(sections, 0.49, 'start_s'), 0);
assert.strictEqual(api.latestIndex(sections, 0.5, 'start_s'), 1);
assert.strictEqual(api.latestIndex(sections, 2, 'start_s'), 2);
assert.strictEqual(api.latestIndex(events, 0.5, 'time_s'), 2);
assert.strictEqual(api.latestIndex(events, 0.1, 'time_s'), 0);
assert.strictEqual(api.formatTime(65.4329), '1:05.432');
assert.strictEqual(api.eventDescription({kind: 'crab-canon', notes: [
  {voice: 'recta', swara: 'Sa', ratio: '1/1'}
]}), 'crab canon · recta: Sa (1/1)');
assert.strictEqual(api.eventDescription({kind: 'rest', notes: []}), 'rest · no new articulation');
console.log('PASS: player timing, duplicate-onset, formatting and description checks');
'''
        prefix = "const fs=require('fs'),vm=require('vm');const context={};vm.createContext(context);"
        prefix += "vm.runInContext(" + json.dumps(script) + ",context);const api=context.CodexCanonPlayer;"
        output = self.run_script(prefix + checks)
        self.assertIn("PASS:", output)


if __name__ == "__main__":
    unittest.main()
