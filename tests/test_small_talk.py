import unittest

from backend.query.answer import small_talk_response


class SmallTalkResponseTests(unittest.TestCase):
    def test_greeting_is_recognized_with_punctuation(self):
        self.assertEqual(
            small_talk_response(" Hello! "),
            "Hello! How can I help you with this website?",
        )

    def test_website_question_is_not_treated_as_small_talk(self):
        self.assertIsNone(small_talk_response("What are your return policies?"))


if __name__ == "__main__":
    unittest.main()
