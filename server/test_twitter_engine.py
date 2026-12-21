"""Offline checks for the Twitter engine. Run from server/ with python -m unittest test_twitter_engine."""

from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

import httpx

from app.engines.twitter_engine import TwitterEngine, settings


class TwitterFetchTests(IsolatedAsyncioTestCase):
    def mocked(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def setUp(self):
        self.engine = TwitterEngine("engine", "project", {})
        self.mocked(patch.object(settings, "twitter_api_key", "offline"))
        client = self.mocked(patch("app.engines.twitter_engine.httpx.AsyncClient"))
        self.get = client.return_value.__aenter__.return_value.get
        self.sleep = self.mocked(patch("app.engines.twitter_engine.asyncio.sleep"))
        self.gone = httpx.Response(410, json={"code": "service_discontinued"})

    async def test_shutdown_is_not_an_empty_search(self):
        self.get.return_value = self.gone
        with self.assertRaisesRegex(RuntimeError, "410"):
            await self.engine.fetch(["first", "second"])
        self.get.assert_awaited_once()
        self.sleep.assert_not_awaited()

    async def test_shutdown_keeps_posts_already_fetched(self):
        page = httpx.Response(200, json={"tweets": [{"id": "1", "text": "sample"}]})
        self.get.side_effect = [page, self.gone]
        posts = await self.engine.fetch(["first", "second", "third"])
        self.assertEqual([p.external_id for p in posts], ["1"])
        self.assertEqual(self.get.await_count, 2)
        self.sleep.assert_awaited_once_with(6)

    async def test_normal_empty_search_still_returns_a_list(self):
        self.get.return_value = httpx.Response(200, json={"tweets": []})
        self.assertEqual(await self.engine.fetch(["first"]), [])
