import unittest
from pathlib import Path
from unittest import mock

import lesson
from lesson import Entry, Note, check_entries, line_pinyin, split_lines


def entry(line, character, pinyin, meaning="x", notes=()):
    return Entry(line, character, pinyin, meaning, list(notes))


class ReadingTests(unittest.TestCase):
    def test_sample_file(self):
        text = lesson.read_lesson(Path(__file__).with_name("sample_lesson.txt"))
        lines, other = split_lines(text)
        self.assertEqual(len(lines), 6)
        self.assertEqual(lines[3], "大男人 主义 big man ism")
        self.assertEqual(other, [])

    def test_browser_spaces_repeats_and_headings(self):
        lines, other = split_lines("Lesson 12\r\n饭店\u00a0\r\n\r\n离\u3000机场\r\n饭店\r\n")
        self.assertEqual(lines, ["饭店", "离 机场"])
        self.assertEqual(other, ["Lesson 12"])

    def test_clipboard_is_read_as_utf8(self):
        with mock.patch("lesson.subprocess.run") as run:
            run.return_value.stdout = "饭店".encode()
            self.assertEqual(lesson.read_lesson(), "饭店")

    def test_missing_file(self):
        with self.assertRaises(lesson.UserError):
            lesson.read_lesson("/no/such/file.txt")


class PinyinTests(unittest.TestCase):
    def test_numbered_to_marks(self):
        for text, expected in {
            "yu4qi2 expect": "yùqí",
            "gui3 hun2 ghost": "guǐhún",
            "lou2ti1": "lóutī",
            "lv4shi1": "lǜshī",
            "lu:4shi1": "lǜshī",
            "xue2sheng5": "xuésheng",
            "liu2xing2": "liúxíng",
            "饭店": "",
        }.items():
            self.assertEqual(line_pinyin(text), expected, text)


class CheckTests(unittest.TestCase):
    def flags(self, line, *entries):
        check_entries([line], list(entries))
        return [flag for e in entries for flag in e.flags]

    def test_silent_pinyin_change_is_flagged(self):
        flags = self.flags("预期 yu4qi2 expect", entry("预期 yu4qi2 expect", "预期", "Yùqī"))
        self.assertEqual(flags, ["pinyin differs from the lesson (yùqí)"])

    def test_pinyin_note_replaces_the_flag(self):
        note = Note("pinyin", "yu4qi2", "期 is first tone")
        line = "预期 yu4qi2 expect"
        self.assertEqual(self.flags(line, entry(line, "预期", "Yùqī", notes=[note])), [])

    def test_missing_umlaut_and_neutral_tone_are_flagged(self):
        self.assertTrue(self.flags("律师 lu4shi1", entry("律师 lu4shi1", "律师", "Lǜshī")))
        self.assertTrue(self.flags("行李 xing2li3", entry("行李 xing2li3", "行李", "Xíngli")))

    def test_formatting_differences_are_not_flagged(self):
        line = "热爱 re4ai4 love"
        self.assertEqual(self.flags(line, entry(line, "热爱", "Rè'ài")), [])
        line = "机场 ji1chang3"
        self.assertEqual(self.flags(line, entry(line, "机场", "Jīch\u0251\u030cng")), [])

    def test_partial_pinyin_on_a_split_line(self):
        line = "离 机场 ji1chang3 airport"
        pair = entry(line, "离", "Lí"), entry(line, "机场", "Jīchǎng")
        self.assertEqual(self.flags(line, *pair), [])

    def test_missing_unknown_repeated_and_empty(self):
        entries = [entry("饭店", "饭店", "Fàndiàn"), entry("饭店", "饭店", "Fàndiàn"),
                   entry("别的", "别的", "Biéde"), entry("酒店", "酒店", "")]
        kept, missing, repeated = check_entries(["饭店", "酒店", "首尔"], entries)
        self.assertEqual([e.character for e in kept], ["饭店", "别的", "酒店"])
        self.assertEqual((missing, repeated), (["首尔"], ["饭店"]))
        self.assertEqual(kept[1].flags, ["not matched to a lesson line"])
        self.assertEqual(kept[2].flags, ["pinyin is empty"])

    def test_split_part_does_not_replace_a_whole_line_word(self):
        entries = [entry("离 学校", "离", "Lí"), entry("离 学校", "学校", "Xuéxiào"),
                   entry("学校", "学校", "Xuéxiào")]
        kept, _, repeated = check_entries(["离 学校", "学校"], entries)
        self.assertEqual((len(kept), repeated), (3, []))

    def test_source_line_spacing_may_differ(self):
        e = entry("离机场", "离机场", "Lí jīchǎng")
        _, missing, _ = check_entries(["离 机场"], [e])
        self.assertEqual((missing, e.source_line, e.flags), ([], "离 机场", []))
