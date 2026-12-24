"""Tests for the plugin scripts. Run: python3 -m unittest discover -s tests -v

Everything is written to temporary directories; HOME is redirected so the real
~/Documents/design-workspaces is never touched. No network access is used.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
FIXTURES = ROOT / "tests" / "fixtures"
sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True

import create_contact_sheet  # noqa: E402
import create_release  # noqa: E402
import fetch_reference  # noqa: E402
import generate_tokens_css  # noqa: E402
import handoff  # noqa: E402
import init_workspace  # noqa: E402
import inventory_assets  # noqa: E402
import revision  # noqa: E402
import sample_colors  # noqa: E402
import validate_design  # noqa: E402
import validate_workspace  # noqa: E402
import vdw_common as c  # noqa: E402
import vdw_images  # noqa: E402
import workspace_state  # noqa: E402


class TempCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        patcher = mock.patch.dict(os.environ, {"HOME": str(self.tmp / "home")})
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_script(self, name: str, *args: str) -> subprocess.CompletedProcess:
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        return subprocess.run([sys.executable, str(SCRIPTS / name), *args], capture_output=True,
                              text=True, env=env, timeout=60)

    def new_workspace(self, name: str = "Test Project") -> Path:
        return init_workspace.init_workspace(name, str(self.tmp / "ws"))

    def to_under_review(self) -> Path:
        ws = self.new_workspace()
        for image in ("screen.png", "screen-copy.png"):
            shutil.copy(FIXTURES / "images" / image, ws / "input/screenshots" / image)
        self.assertEqual(self.run_script("inventory_assets.py", str(ws)).returncode, 0)
        workspace_state.transition(ws, "references-ingested", "test")
        for folder in ("analysis", "design-system", "preview"):
            shutil.copytree(FIXTURES / "project" / folder, ws / folder, dirs_exist_ok=True)
        workspace_state.transition(ws, "analyzed", "test")
        workspace_state.transition(ws, "design-system-ready", "test")
        self.assertEqual(self.run_script("generate_tokens_css.py", str(ws)).returncode, 0)
        workspace_state.transition(ws, "preview-ready", "test")
        workspace_state.transition(ws, "under-review", "test")
        (ws / "review/final-review-report.md").write_text("# Test report\n", encoding="utf-8")
        return ws

    def approve(self, ws: Path) -> str:
        revision_number = c.load_workspace(ws)["current_revision"]
        return create_release.create_release(ws, f"APPROVE revision {revision_number}",
                                             create_release.fingerprint(ws), "Yes, I approve.")


class CliTests(unittest.TestCase):
    def test_every_script_has_help(self) -> None:
        for script in SCRIPTS.glob("*.py"):
            if script.name.startswith("vdw_"):
                continue
            with self.subTest(script=script.name):
                done = subprocess.run([sys.executable, "-B", str(script), "--help"],
                                      capture_output=True, text=True, timeout=30)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn("usage", done.stdout.lower())


class WorkspaceTests(TempCase):
    def test_project_brief_is_created_and_is_not_a_reference(self) -> None:
        ws = self.new_workspace()
        self.assertTrue((ws / "input/project-brief.md").is_file())
        self.assertEqual(inventory_assets.scan(ws / "input")["reference_count"], 0)

    def test_init_creates_valid_workspace(self) -> None:
        ws = self.new_workspace()
        data = c.load_workspace(ws)
        self.assertEqual(data["status"], "initialized")
        self.assertEqual(data["approval"]["status"], "not-approved")
        self.assertEqual(data["output_language"], "en")
        self.assertEqual(validate_workspace.validate(ws), ([], []))
        self.assertEqual(list((ws / "preview").iterdir()), [])

    def test_default_location_and_persian(self) -> None:
        ws = init_workspace.init_workspace("\u0641\u0631\u0648\u0634\u06af\u0627\u0647 \u0645\u0646", language="fa")
        self.assertEqual(ws, self.tmp / "home/Documents/design-workspaces/\u0641\u0631\u0648\u0634\u06af\u0627\u0647-\u0645\u0646")
        self.assertEqual(c.resolve_workspace("\u0641\u0631\u0648\u0634\u06af\u0627\u0647-\u0645\u0646"), ws)

    def test_no_overwrite(self) -> None:
        ws = self.new_workspace()
        before = (ws / "workspace.json").read_text()
        done = self.run_script("init_workspace.py", "Other", "--path", str(ws))
        self.assertEqual(done.returncode, c.EXIT_CONFLICT)
        self.assertEqual((ws / "workspace.json").read_text(), before)

    def test_plugin_root_protected(self) -> None:
        link = self.tmp / "link"
        link.symlink_to(ROOT)
        for target in (ROOT / "ws", ROOT / "examples" / "new", link / "ws"):
            with self.subTest(target=target):
                done = self.run_script("init_workspace.py", "X", "--path", str(target))
                self.assertEqual(done.returncode, c.EXIT_UNSAFE, done.stderr)
                self.assertFalse(target.exists())
        example = ROOT / "examples/sample-workspace"
        done = self.run_script("inventory_assets.py", str(example))
        self.assertEqual(done.returncode, c.EXIT_UNSAFE)

    def test_other_plugin_copies_are_protected(self) -> None:
        copy = self.tmp / "clone"
        shutil.copytree(ROOT / ".claude-plugin", copy / ".claude-plugin")
        done = self.run_script("init_workspace.py", "X", "--path", str(copy / "ws"))
        self.assertEqual(done.returncode, c.EXIT_UNSAFE, done.stderr)
        self.assertFalse((copy / "ws").exists())

    def test_validation_detects_problems(self) -> None:
        ws = self.new_workspace()
        shutil.rmtree(ws / "handoff")
        (ws / "handoff").symlink_to(self.tmp)
        (ws / "stray.txt").write_text("x")
        errors, warnings = validate_workspace.validate(ws)
        self.assertTrue(any("escapes" in e for e in errors))
        self.assertTrue(any("stray.txt" in w for w in warnings))
        with self.assertRaises(c.VDWError):
            c.resolve_workspace(str(ws))

    def test_state_machine(self) -> None:
        ws = self.new_workspace()
        for target in ("approved", "handoff-ready", "preview-ready", "analyzed"):
            with self.subTest(target=target), self.assertRaises(c.VDWError):
                workspace_state.transition(ws, target, "skip")
        with self.assertRaises(c.VDWError):  # gate: no inventory yet
            workspace_state.transition(ws, "references-ingested", "")
        with self.assertRaises(c.VDWError):
            c.check_transition("initialized", "approved")
        with self.assertRaises(c.VDWError):
            c.check_transition("approved", "analyzed")
        c.check_transition("approved", "under-review")
        c.check_transition("design-system-ready", "references-ingested")
        for current in ("preview-ready", "under-review"):
            with self.assertRaises(c.VDWError):
                c.check_transition(current, "references-ingested")

    def test_sample_workspace_is_valid_and_contains_no_results(self) -> None:
        example = ROOT / "examples/sample-workspace"
        self.assertEqual(validate_workspace.validate(example)[0], [])
        for folder in ("analysis", "design-system", "preview", "approved", "handoff"):
            self.assertEqual(list(c.iter_files(example / folder)), [])


class AssetTests(TempCase):
    def test_inventory(self) -> None:
        result = inventory_assets.scan(FIXTURES / "images")
        files = {f["path"]: f for f in result["files"]}
        self.assertEqual((files["screen.png"]["width"], files["screen.png"]["height"]), (40, 30))
        self.assertEqual((files["logo.svg"]["width"], files["logo.svg"]["height"]), (24, 16))
        self.assertIsNone(files["corrupted.png"]["width"])
        self.assertEqual(result["duplicates"], [["screen-copy.png", "screen.png"]])

    def test_jpeg_and_webp_dimensions(self) -> None:
        jpeg = self.tmp / "a.jpg"
        jpeg.write_bytes(b"\xff\xd8\xff\xc0\x00\x11\x08\x00\x14\x00\x28\x03" + b"\x00" * 12)
        webp = self.tmp / "a.webp"
        webp.write_bytes(b"RIFF\x1e\x00\x00\x00WEBPVP8X\x0a\x00\x00\x00\x00\x00\x00\x00"
                         b"\x27\x00\x00\x1d\x00\x00")
        self.assertEqual(vdw_images.image_size(jpeg), (40, 20))
        self.assertEqual(vdw_images.image_size(webp), (40, 30))

    def test_contact_sheet(self) -> None:
        done = self.run_script("create_contact_sheet.py", str(FIXTURES / "images"),
                               "--output", str(self.tmp / "sheet"), "--format", "svg", "--columns", "2")
        self.assertEqual(done.returncode, 0, done.stderr)
        text = (self.tmp / "sheet.svg").read_text()
        self.assertIn("corrupted.png", text)
        self.assertIn("unreadable", text)
        self.assertEqual(text.count("data:image/"), 3)

    @unittest.skipUnless(create_contact_sheet.pillow_available(), "Pillow not installed")
    def test_contact_sheet_png(self) -> None:
        done = self.run_script("create_contact_sheet.py", str(FIXTURES / "images"),
                               "--output", str(self.tmp / "sheet"), "--format", "png")
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_color_sampling(self) -> None:
        result = sample_colors.analyze(FIXTURES / "images/screen.png")
        self.assertEqual([x["hex"] for x in result["colors"]], ["#F7F5F0", "#1F3A5F"])
        points = sample_colors.analyze(FIXTURES / "images/screen.png", points=[(0, 0)])
        self.assertEqual(points["points"][0]["hex"], "#1F3A5F")
        with self.assertRaises(c.VDWError):
            sample_colors.analyze(FIXTURES / "images/corrupted.png")


class FetchTests(TempCase):
    @staticmethod
    def resolver(address: str):
        return lambda host, port, **kwargs: [(2, 1, 6, "", (address, port))]

    def test_unsafe_urls_rejected(self) -> None:
        public = self.resolver("93.184.216.34")
        for url in ("file:///etc/passwd", "javascript:alert(1)", "data:text/html,x", "ftp://host/x",
                    "http://localhost/", "http://printer.local/", "http://user:pw@site.test/",
                    "http://site.test/a b"):
            with self.subTest(url=url), self.assertRaises(c.VDWError):
                fetch_reference.validate_url(url, public)

    def test_private_addresses_rejected(self) -> None:
        for address in ("127.0.0.1", "10.0.0.5", "192.168.1.1", "172.16.0.1", "169.254.169.254",
                        "100.64.0.1", "0.0.0.0", "224.0.0.1", "::1", "fe80::1", "fd00::1",
                        "::ffff:127.0.0.1", "64:ff9b::7f00:1", "2002:7f00:1::1"):
            with self.subTest(address=address), self.assertRaises(c.VDWError):
                fetch_reference.validate_url("http://site.test/", self.resolver(address))
        parts = fetch_reference.validate_url("https://site.test/p?q=1", self.resolver("93.184.216.34"))
        self.assertEqual(parts, ("https", "site.test", 443, "/p?q=1", "93.184.216.34"))

    def test_retrieval_with_stubbed_network(self) -> None:
        pages = {
            "https://site.test/": ("text/html", b'<link rel="stylesheet" href="a.css"><script src="x.js">'
                                   b'</script><img src="https://other.test/i.png"><img src="/l.svg">'),
            "https://site.test/a.css": ("text/css", b"body{color:#111}"),
            "https://site.test/l.svg": ("image/svg+xml", b"<svg/>"),
        }
        requested = []

        def fake(url: str, limit: int = 0):
            requested.append(url)
            mime, body = pages[url]
            return fetch_reference.Response(url, 200, {"content-type": mime}, body)

        record = fetch_reference.retrieve("https://site.test/", self.tmp / "out", True, fake)
        self.assertEqual(record["status"], "retrieved")
        self.assertEqual([f["file"] for f in record["files"]],
                         ["page.html.txt", "style-01.css", "image-03.svg.txt"])
        self.assertNotIn("https://site.test/x.js", requested)
        self.assertNotIn("https://other.test/i.png", requested)
        self.assertTrue(record["javascript_dependent_suspected"])
        self.assertTrue(record["screenshots_required"])
        self.assertFalse(record["rendered_screenshot_obtained"])

    def test_cli_rejects_file_scheme(self) -> None:
        ws = self.new_workspace()
        (ws / "input/sources.md").write_text("## URLs\n\n- file:///etc/passwd\n- http://127.0.0.1/\n")
        done = self.run_script("fetch_reference.py", str(ws), "--from-sources")
        self.assertEqual(done.returncode, c.EXIT_INVALID)
        self.assertEqual(sum(l.startswith("rejected") for l in done.stdout.splitlines()), 2)
        self.assertFalse((ws / "input/retrieved").exists())


class TransportTests(unittest.TestCase):
    """The real fetch() code against a loopback server (URL validation stubbed per test)."""

    def setUp(self) -> None:
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path in ("/redirect", "/escape"):
                    self.send_response(302)
                    self.send_header("Location", "/ok" if self.path == "/redirect" else "file:///etc/passwd")
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"x" * (100 if self.path == "/big" else 5))

            def log_message(self, *args) -> None:
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        port = self.server.server_port
        real = fetch_reference.validate_url

        def loopback(url: str):
            if url.startswith("http://site.test/"):
                return "http", "site.test", port, url[len("http://site.test"):], "127.0.0.1"
            return real(url)

        patcher = mock.patch.object(fetch_reference, "validate_url", loopback)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_fetch_redirect_and_limits(self) -> None:
        response = fetch_reference.fetch("http://site.test/redirect")
        self.assertEqual((response.status, response.body, response.url), (200, b"xxxxx", "http://site.test/ok"))
        with self.assertRaises(c.VDWError):
            fetch_reference.fetch("http://site.test/big", limit=10)
        with self.assertRaises(c.VDWError) as caught:
            fetch_reference.fetch("http://site.test/escape")
        self.assertEqual(caught.exception.code, c.EXIT_UNSAFE)


class DesignTests(TempCase):
    def test_tokens(self) -> None:
        errors, warnings = validate_design.validate_tokens(FIXTURES / "project/design-system/tokens.json")
        self.assertEqual((errors, warnings), ([], []))
        bad = self.tmp / "tokens.json"
        bad.write_text(json.dumps({"color": {"primary": {"main": "red; } body {"}}}))
        errors, _ = validate_design.validate_tokens(bad)
        self.assertTrue(any("invalid token value" in e for e in errors))
        self.assertTrue(any("spacing" in e for e in errors))
        self.assertIn("--font-size-md: 16px;", generate_tokens_css.to_css({"fontSize": {"md": "16px"}}))

    def test_unfilled_token_template_is_rejected(self) -> None:
        errors, _ = validate_design.validate_tokens(ROOT / "templates/design-system/tokens.template.json")
        self.assertTrue(errors)

    def test_valid_preview_and_broken_references(self) -> None:
        ws = self.to_under_review()
        result = validate_design.validate(ws)
        self.assertEqual(result.errors, [])
        page = ws / "preview/screens/home.html"
        page.write_text(page.read_text().replace("../assets/logo.svg", "https://cdn.test/a.png")
                        .replace("</main>", '<img src="../../input/sources.md" alt=""></main>'))
        (ws / "preview/styles.css").write_text(".x { color: var(--missing); background: url(no.png); }")
        text = "\n".join(validate_design.validate(ws).errors)
        for expected in ("external or unsafe", "leaves preview/", "--missing", "missing file: no.png"):
            self.assertIn(expected, text)

    def test_missing_required_screen(self) -> None:
        ws = self.to_under_review()
        data = c.load_workspace(ws)
        data["required_screens"] = ["checkout"]
        c.save_workspace(ws, data)
        self.assertIn("required screen is missing: checkout", validate_design.validate(ws).errors)


class ReleaseTests(TempCase):
    def test_confirmation_required_and_bound_to_reviewed_design(self) -> None:
        ws = self.to_under_review()
        reviewed = create_release.fingerprint(ws)
        with self.assertRaises(c.VDWError):
            create_release.create_release(ws, "yes", reviewed, "yes")
        styles = ws / "preview/styles.css"
        styles.write_text(styles.read_text() + "\n/* changed after review */\n")
        with self.assertRaises(c.VDWError):
            create_release.create_release(ws, "APPROVE revision 1", reviewed, "yes")
        self.assertEqual(c.load_workspace(ws)["status"], "under-review")
        self.assertEqual(list((ws / "approved/releases").iterdir()), [])

    def test_release_is_immutable_and_never_overwritten(self) -> None:
        ws = self.to_under_review()
        self.assertEqual(self.approve(ws), "v1")
        data = c.load_workspace(ws)
        self.assertEqual((data["status"], data["approval"]["version"]), ("approved", "v1"))
        create_release.verify_release(ws, "v1")
        release = ws / "approved/releases/v1"
        self.assertEqual((release / "release-manifest.json").stat().st_mode & 0o222, 0)
        before = c.hash_tree(release)
        with self.assertRaises(c.VDWError):  # not under review any more
            self.approve(ws)

        revision.start(ws, "Make it warmer")
        data = c.load_workspace(ws)
        self.assertEqual((data["status"], data["approval"]["status"]), ("under-review", "not-approved"))
        with self.assertRaises(c.VDWError):  # open revision
            self.approve(ws)
        styles = ws / "preview/styles.css"
        styles.write_text(styles.read_text() + "\n.warm { color: var(--color-primary-main); }\n")
        changes = revision.finish(ws, ["Added warm class: feedback"], [])
        self.assertEqual(changes, ["modified: preview/styles.css"])
        with self.assertRaises(c.VDWError):  # duplicate version
            create_release.create_release(ws, "APPROVE revision 2", create_release.fingerprint(ws),
                                          "ok", "v1")
        self.assertEqual(self.approve(ws), "v2")
        self.assertEqual(c.hash_tree(release), before)
        self.assertTrue((ws / "review/revisions/revision-1/preview/index.html").is_file())
        self.assertEqual(validate_workspace.validate(ws)[0], [])

    def test_rollback_when_manifest_update_fails(self) -> None:
        ws = self.to_under_review()
        with mock.patch.object(c, "save_workspace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.approve(ws)
        self.assertEqual(list((ws / "approved/releases").iterdir()), [])
        self.assertEqual(c.load_workspace(ws)["status"], "under-review")


class HandoffTests(TempCase):
    def fill(self, ws: Path) -> None:
        for name in handoff.DOCS:
            path = ws / "handoff" / name
            head = path.read_text().split("\n## ")[0].split("\n| ")[0].split("\nEach criterion")[0]
            path.write_text(head + "\n## Home (`home`)\n\n## Button (`button`)\n\npreview/assets/logo.svg\n")

    def test_requires_approval(self) -> None:
        ws = self.to_under_review()
        with self.assertRaises(c.VDWError):
            handoff.prepare(ws)
        self.assertEqual(list((ws / "handoff").iterdir()), [])

    def test_flow_integrity_and_versions(self) -> None:
        ws = self.to_under_review()
        self.approve(ws)
        self.assertEqual(handoff.prepare(ws), "v1")
        self.assertTrue(handoff.validate(ws))  # skeletons still have placeholders
        self.fill(ws)
        self.assertEqual(handoff.validate(ws), [])
        self.assertEqual(c.load_workspace(ws)["status"], "handoff-ready")
        tokens = json.loads((ws / "handoff/design-tokens.json").read_text())
        self.assertEqual(tokens["release_version"], "v1")
        self.assertEqual(tokens["release_manifest_sha256"],
                         c.sha256_file(ws / "approved/releases/v1/release-manifest.json"))

        revision.start(ws, "change")
        revision.finish(ws, ["none: test"], [])
        with self.assertRaises(c.VDWError):  # candidate not approved
            handoff.prepare(ws)
        self.assertEqual(handoff.prepare(ws, "v1"), "v1")
        self.approve(ws)
        self.assertEqual(handoff.prepare(ws), "v2")
        self.assertEqual(len(list((ws / "handoff/archive").iterdir())), 1)
        self.assertIn("Release: v2", (ws / "handoff/implementation-spec.md").read_text())

    def test_tampered_release_is_refused(self) -> None:
        ws = self.to_under_review()
        self.approve(ws)
        target = ws / "approved/releases/v1/final-design/preview/styles.css"
        os.chmod(target, 0o644)
        target.write_text("/* tampered */")
        with self.assertRaises(c.VDWError):
            handoff.prepare(ws)


if __name__ == "__main__":
    unittest.main()
