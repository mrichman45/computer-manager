"""Run:  python3 -m unittest test_nyarch_extras   (from this folder)"""
import tomllib
import unittest

import nyarch_extras as x

IMP = "~/.config/alacritty/nyarch.toml"
MYOU = "[CUSTOM]\nmonitor = 0\n#pywal=True\n#on_change_hook = notify-send hi\nlight = False\n"


class ColourToolSettings(unittest.TestCase):
    def test_set_then_put_back_commented(self):
        on = x.ini_set(MYOU, "CUSTOM", "pywal", "True")
        self.assertEqual(x.ini_get(on, "pywal"), "pywal = True")
        off = x.ini_put(on, "pywal", None)
        self.assertIsNone(x.ini_get(off, "pywal"))
        self.assertIn("light = False", off)

    def test_put_back_an_original_value(self):
        mine = MYOU.replace("#pywal=True", "pywal = False")
        on = x.ini_set(mine, "CUSTOM", "pywal", "True")
        back = x._put_line(on, "pywal", "pywal = False")
        self.assertEqual(x.ini_get(back, "pywal"), "pywal = False")
        self.assertEqual(back.count("pywal"), 1)

    def test_saved_line_comes_back_word_for_word(self):
        saved = x.ini_raw(MYOU, "pywal")
        on = x.ini_set(MYOU, "CUSTOM", "pywal", "True")
        self.assertEqual(x._put_line(on, "pywal", saved), MYOU)

    def test_key_that_was_absent_is_removed_again(self):
        base = "[CUSTOM]\nlight = False\n"
        self.assertIsNone(x.ini_raw(base, "pywal"))
        self.assertEqual(x.ini_del(x.ini_set(base, "CUSTOM", "pywal", "True"), "pywal"), base)

    def test_inserted_under_section_when_absent(self):
        out = x.ini_set("[CUSTOM]\nlight = False\n", "CUSTOM", "on_change_hook", "/h")
        lines = out.splitlines()
        self.assertLess(lines.index("[CUSTOM]"), lines.index("on_change_hook = /h"))

    def test_multiline_value_refused(self):
        with self.assertRaises(SystemExit):
            x.ini_set(MYOU, "CUSTOM", "on_change_hook", "a\nrm -rf ~")


class HarunaConfig(unittest.TestCase):
    MINE = "Counter=2\n\n[Command_0]\nCommand=cycle mute\nType=shortcut\n\n[Shortcuts]\nCommand_0=M\n"

    def test_add_then_remove_gives_back_the_file(self):
        t = x.kc_set(self.MINE, "Command_nyarch_skip90", "Command", "seek 90 relative")
        t = x.kc_set(t, "Command_nyarch_skip90", "Type", "shortcut")
        t = x.kc_set(t, "Shortcuts", "Command_nyarch_skip90", "Alt+Right")
        self.assertIn("Command_0=M", t)
        self.assertIn("[Command_nyarch_skip90]", t)
        t = x.kc_delk(x.kc_delg(t, "Command_nyarch_skip90"), "Shortcuts", "Command_nyarch_skip90")
        self.assertEqual(t, self.MINE)

    def test_setting_again_replaces_not_duplicates(self):
        t = x.kc_set(x.kc_set("", "G", "K", "1"), "G", "K", "2")
        self.assertEqual(t, "[G]\nK=2\n")

    def test_removing_our_only_key_drops_the_empty_group(self):
        t = x.kc_set("", "Shortcuts", "Command_nyarch_skip90", "Alt+Right")
        self.assertEqual(x.kc_delk(t, "Shortcuts", "Command_nyarch_skip90"), "")

    def test_newlines_refused(self):
        with self.assertRaises(SystemExit):
            x.kc_set("", "G", "K", "seek 90\n[Shortcuts]")


class Alacritty(unittest.TestCase):
    def roundtrip(self, text):
        on = x.ala_add(text, IMP)
        self.assertTrue(x.ala_has(on, IMP))
        tomllib.loads(on)
        self.assertEqual(x.ala_add(on, IMP), on)          # twice = once
        return on, x.ala_del(on, IMP)

    def test_empty_file(self):
        on, off = self.roundtrip("")
        self.assertEqual(off, "")

    def test_existing_tables_untouched(self):
        cfg = 'live_config_reload = true\n\n[window]\nopacity = 1.0\n\n[font]\nsize = 12\n'
        on, off = self.roundtrip(cfg)
        self.assertEqual(tomllib.loads(on)["window"]["opacity"], 1.0)   # theirs still wins
        self.assertEqual(off, cfg)

    def test_general_table_without_import(self):
        cfg = '[general]\nlive_config_reload = true\n\n[font]\nsize = 11\n'
        on, off = self.roundtrip(cfg)
        self.assertEqual(off, cfg)

    def test_existing_import_list_is_left_to_the_person(self):
        for cfg in ('[general]\nimport = ["~/x.toml"]\n', 'import = ["~/x.toml"]\n'):
            with self.assertRaises(SystemExit) as e:
                x.ala_add(cfg, IMP)
            self.assertEqual(e.exception.code, 3)

    def test_broken_file_is_not_touched(self):
        with self.assertRaises(SystemExit):
            x.ala_add("[window\nopacity=", IMP)


class Fastfetch(unittest.TestCase):
    MINE = """// my setup
{
    "$schema": "https://example/schema.json",
    /* logo */
    "logo": { "type": "builtin", "source": "cachyos", },
    "display": { "separator": " // " },
    "modules": ["title", "cpu", "gpu", "memory", "disk",],
}
"""

    def test_keeps_everything_but_the_logo(self):
        import json
        out = json.loads(x._strip_jsonc(x.ff_merge(self.MINE, "~/a")))
        self.assertEqual(out["modules"], ["title", "cpu", "gpu", "memory", "disk"])
        self.assertEqual(out["display"]["separator"], " // ")     # "//" inside a string survives
        self.assertEqual(out["logo"]["type"], "file-raw")
        self.assertEqual(out["logo"]["source"], "~/a")

    def test_no_config_uses_fastfetchs_default_list(self):
        import json
        out = json.loads(x._strip_jsonc(x.ff_merge("", "~/a", "Title:Separator:OS:CPU:GPU:Memory:Break:Colors\n")))
        self.assertEqual(out["modules"], ["Title", "Separator", "OS", "CPU", "GPU", "Memory", "Break", "Colors"])

    def test_never_writes_a_config_with_no_information(self):
        with self.assertRaises(SystemExit):
            x.ff_merge("", "~/a", "")
        with self.assertRaises(SystemExit):
            x.ff_merge('{"logo": {"type": "small"}}', "~/a", "")

    def test_broken_config_is_not_touched(self):
        with self.assertRaises(SystemExit):
            x.ff_merge('{ "modules": [ ', "~/a")


if __name__ == "__main__":
    unittest.main()
