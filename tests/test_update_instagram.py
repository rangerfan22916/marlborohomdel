import unittest

from scripts import update_instagram


class UpdateInstagramTests(unittest.TestCase):
    def test_media_response_keeps_three_instagram_permalinks(self):
        payload = {
            "data": [
                {"id": str(index), "permalink": f"https://www.instagram.com/p/post{index}/"}
                for index in range(5)
            ]
        }

        self.assertEqual(
            update_instagram.parse_media_response(payload),
            [
                "https://www.instagram.com/p/post0/",
                "https://www.instagram.com/p/post1/",
                "https://www.instagram.com/p/post2/",
            ],
        )

    def test_media_response_rejects_external_permalink(self):
        payload = {"data": [{"id": "1", "permalink": "https://example.com/post"}]}

        with self.assertRaisesRegex(update_instagram.InstagramUpdateError, "outside instagram.com"):
            update_instagram.parse_media_response(payload)

    def test_homepage_updates_only_the_marked_instagram_section(self):
        source = (
            '<div class="instagram-post-grid">\n'
            "<!-- AUTO-INSTAGRAM-START -->old posts<!-- AUTO-INSTAGRAM-END -->\n"
            "</div>"
        )

        updated = update_instagram.update_homepage(
            source,
            ["https://www.instagram.com/p/newpost/"],
        )

        self.assertIn('data-instgrm-permalink="https://www.instagram.com/p/newpost/"', updated)
        self.assertNotIn("old posts", updated)
        self.assertEqual(updated.count("AUTO-INSTAGRAM-START"), 1)


if __name__ == "__main__":
    unittest.main()
