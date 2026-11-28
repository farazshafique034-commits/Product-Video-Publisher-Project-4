from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import SimpleTestCase
from django.urls import reverse

from .campaign_insights import summarize


class CampaignInsightsTests(SimpleTestCase):
    def test_summary_counts_rows_and_identifies_source(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "ADSpend_IQ"
            project.mkdir()
            (project / "campaigns.csv").write_text(
                "Ad Platform\nYouTube\nGoogle\nYouTube\n", encoding="utf-8"
            )
            result = summarize(root, "ADSpend_IQ", ("ad_platform",), ())

        self.assertEqual(result["source"], "ADSpend_IQ/campaigns.csv")
        self.assertEqual(result["rows"], 3)
        self.assertEqual(result["top"], [("YouTube", 2), ("Google", 1)])

    def test_anonymous_user_is_redirected_to_login(self):
        url = reverse("campaign_insights")
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")
