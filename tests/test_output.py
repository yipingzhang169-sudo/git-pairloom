import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from pairloom import output
from pairloom.cli import main, parser, run


class OutputTests(unittest.TestCase):
    def test_html_payload_cannot_end_its_container(self):
        bad = "</script><img src=x onerror=alert(1)>\n\udcfe"
        page = output.html({"input": bad})
        self.assertNotIn("<img", page)
        raw = page.split('type="application/json">')[1].split("</script>")[0]
        self.assertEqual(json.loads(raw)["input"], bad)

    def test_demo_matches_pages(self):
        page = output.html(run(parser().parse_args(["demo"])))
        live = Path(__file__).resolve().parents[1] / "docs" / "index.html"
        self.assertEqual(live.read_text(encoding="utf-8"), page)

    def test_text_escapes_terminal_control_codes(self):
        data = run(parser().parse_args(["demo"]))
        data["paths"] = ["\x1b[2J"]
        self.assertNotIn("\x1b", output.text(data))

    def test_json_and_html_are_consistent_and_no_clobber(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "report.html"
            cmd = ["demo", "--json", "--html", str(file)]
            with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()):
                self.assertEqual(main(cmd), 0)
                data = json.loads(out.getvalue())
                self.assertEqual(file.read_text(encoding="utf-8"), output.html(data))
                self.assertEqual(main(cmd), 2)
                self.assertEqual(main([*cmd, "--force"]), 0)
                self.assertEqual(
                    main(["demo", "--html", str(file.with_suffix(".py"))]), 2
                )

    def test_zero_suggestions_is_success(self):
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main(["demo", "--min-joint", "100"]), 0)
        self.assertIn("No suggestions", out.getvalue())
