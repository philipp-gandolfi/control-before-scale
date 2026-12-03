"""K02 under load: 9 of 10 quotes released within 10 seconds, measured at the client."""

import asyncio
import unittest

from portal.loadtest import run


class LoadTests(unittest.TestCase):
    def test_k02_sixty_parallel_quotes_meet_the_target(self):
        result = asyncio.run(run(quotes=60, concurrency=10, url=None, mail_dir=None))
        self.assertEqual((result["released"], result["failures"]), (60, 0))
        self.assertTrue(result["target_met"], result)
        self.assertGreaterEqual(result["share_within_10_seconds"], 0.9)


if __name__ == "__main__":
    unittest.main()
