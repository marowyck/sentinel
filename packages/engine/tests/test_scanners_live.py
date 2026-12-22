"""Real Gitleaks, OSV-Scanner and Semgrep runs. Skipped where they are not installed."""

import json
import random
import shutil

import pytest

from sentinel_engine.pipeline import analyse
from sentinel_engine.security import gitleaks, osv, semgrep

missing = [name for name in ("gitleaks", "osv-scanner", "semgrep") if not shutil.which(name)]
pytestmark = pytest.mark.skipif(bool(missing), reason=f"not installed: {', '.join(missing)}")

DANGEROUS = {
    "js-eval": ("a.ts", "export const f = (x: string) => eval(x);"),
    "js-child-process-exec": ("a.ts", 'import { exec } from "child_process";\nexport const f = (x: string) => exec(`ls ${x}`);'),
    "js-sql-injection": ("a.js", "export const f = (db, id) => db.query(`select * from t where id = ${id}`);"),
    "js-dangerous-html": ("a.tsx", "export const A = (p: any) => <div dangerouslySetInnerHTML={{ __html: p.html }} />;"),
    "js-jwt-none": ("a.js", "jwt.verify(token, key, { algorithms: ['HS256', 'none'] });"),
    "js-tls-disabled": ("a.js", "new https.Agent({ rejectUnauthorized: false });"),
    "js-weak-hash": ("a.js", 'crypto.createHash("md5").update(x);'),
    "js-insecure-random-token": ("a.js", "const resetToken = Math.random().toString(36);"),
    "js-cors-any-credentials": ("a.js", "app.use(cors({ origin: true, credentials: true }));"),
    "py-eval": ("a.py", "def f(x):\n    return eval(x)\n"),
    "py-shell-true": ("a.py", "import subprocess\ndef f(x):\n    subprocess.run(x, shell=True)\n"),
    "py-sql-injection": ("a.py", 'def f(c, x):\n    c.execute(f"select * from t where id = {x}")\n'),
    "py-unsafe-deserialisation": ("a.py", "import pickle\ndef f(x):\n    return pickle.loads(x)\n"),
    "py-tls-disabled": ("a.py", "import requests\nrequests.get('https://a.b', verify=False)\n"),
    "py-debug-enabled": ("a.py", "app.run(host='0.0.0.0', debug=True)\n"),
    "py-jwt-unverified": ("a.py", "import jwt\njwt.decode(t, options={'verify_signature': False})\n"),
    "py-weak-hash": ("a.py", "import hashlib\nhashlib.md5(b'x')\n"),
    "py-insecure-random-token": ("a.py", "import random\nsession_token = str(random.randint(1, 9))\n"),
    "py-xml-entities": ("a.py", "import xml.etree.ElementTree\nxml.etree.ElementTree.parse(p)\n"),
    "py-template-autoescape-off": ("a.py", "import jinja2\njinja2.Environment(autoescape=False)\n"),
}  # fmt: skip
SAFE = {
    "a.ts": 'import { execFile } from "child_process";\nexport const f = (db: any, id: string) => {\n'
    '  execFile("ls", [id]);\n  db.query("select 1 where id = $1", [id]);\n  const id2 = Math.random();\n};',
    "b.py": "import hashlib, subprocess, yaml\n\n\ndef f(c, x):\n    subprocess.run(['ls', x])\n"
    "    c.execute('select %s', (x,))\n    yaml.safe_load(x)\n    return hashlib.sha256(x)\n",
}


def test_every_pattern_matches_its_example(tmp_path):
    for name, (file, code) in DANGEROUS.items():
        (tmp_path / name).mkdir()
        (tmp_path / name / file).write_text(code)
    found = {
        (f.data["external_id"], f.path.split("/")[0]) for f in semgrep.scan("semgrep", tmp_path)
    }
    assert {(name, name) for name in DANGEROUS} <= found


def test_safe_code_is_not_reported(tmp_path):
    for file, code in SAFE.items():
        (tmp_path / file).write_text(code)
    assert semgrep.scan("semgrep", tmp_path) == []


def test_secret_is_found_and_never_stored(tmp_path):
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789"
    secret = "ghp_" + "".join(random.Random(4).choices(letters, k=36))
    # An ignore file and a config in the repository must not silence the scan.
    (tmp_path / ".gitleaks.toml").write_text('[allowlist]\npaths = [".*"]\n')
    (tmp_path / "a.py").write_text(f'def f():\n    raise E\n    token = "{secret}"\n')
    result = analyse(tmp_path)
    leak = next(f for f in result["findings"] if f["rule_id"] == "SNT-SE001")
    assert (leak["path"], leak["start_line"]) == ("a.py", 3)
    assert secret not in json.dumps(result)
    assert result["score"]["cap"]["limit"] == 79
    assert gitleaks.version("gitleaks")


def test_vulnerable_lockfile(tmp_path):
    """Needs network access to api.osv.dev."""
    lock = {
        "name": "x", "lockfileVersion": 3,
        "packages": {"": {"name": "x"}, "node_modules/lodash": {"version": "4.17.15"}},
    }  # fmt: skip
    (tmp_path / "package-lock.json").write_text(json.dumps(lock))
    found = osv.scan("osv-scanner", tmp_path)
    assert found
    assert all(f.path == "package-lock.json" and f.data["package"] == "lodash" for f in found)
    assert any("4.17.21" in f.data["fixed"] for f in found)


def test_repository_without_lockfile_is_a_clean_run(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    assert osv.scan("osv-scanner", tmp_path) == []
