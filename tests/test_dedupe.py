from app.pipeline.dedupe import DuplicateDetector, canonicalize_url
from app.pipeline.normalize import normalize_job


def _job(source_job_id, url, *, title="Software Engineer", company="Acme", location="Singapore", source="linkedin"):
    return normalize_job({
        "source_job_id": source_job_id, "title": title, "company": company,
        "location": location, "url": url,
    }, source=source)


class TestCanonicalizeUrl:
    def test_strips_tracking_params(self):
        url = "https://www.linkedin.com/jobs/view/12/?utm_source=alert&ref_campaign=x&position=5"
        assert canonicalize_url(url) == "https://www.linkedin.com/jobs/view/12"

    def test_strips_fragment_and_lowercases_host(self):
        assert canonicalize_url("HTTPS://Example.com/Jobs/#top") == "https://example.com/Jobs"

    def test_keeps_non_tracking_params(self):
        assert canonicalize_url("https://x.io/job/1?page=2&q=python&utm_source=x") == "https://x.io/job/1?page=2&q=python"

    def test_trailing_slash_normalized(self):
        assert canonicalize_url("https://x.io/job/1/") == "https://x.io/job/1"

    def test_garbage_passthrough(self):
        assert canonicalize_url("not a url") == "not a url"


class TestDuplicateDetector:
    def test_duplicate_by_canonical_url(self):
        detector = DuplicateDetector()
        a = _job("1", "https://x.io/job/1/?utm_source=a")
        b = _job("2", "https://x.io/job/1/")
        assert not detector.check(a).duplicate
        assert detector.check(b).reason == "duplicate_url"

    def test_duplicate_by_source_id(self):
        detector = DuplicateDetector()
        a = _job("9", "https://x.io/job/a")
        b = _job("9", "https://x.io/job/b")  # same source id, different url
        assert not detector.check(a).duplicate
        assert detector.check(b).reason == "duplicate_source_id"

    def test_source_ids_scoped_per_source(self):
        detector = DuplicateDetector()
        a = _job("5", "https://x.io/linkedin/5")
        b = _job("5", "https://x.io/jobstreet/5", source="jobstreet", location="Kuala Lumpur")
        assert not detector.check(a).duplicate
        assert not detector.check(b).duplicate

    def test_duplicate_by_fingerprint_across_sources(self):
        detector = DuplicateDetector()
        a = _job("1", "https://x.io/li/1")
        b = _job("2", "https://x.io/js/2", source="jobstreet")
        assert not detector.check(a).duplicate
        assert detector.check(b).reason == "duplicate_fingerprint"

    def test_distinct_openings_kept(self):
        detector = DuplicateDetector()
        a = _job("1", "https://x.io/1", location="Singapore")
        b = _job("2", "https://x.io/2", location="Kuala Lumpur")
        assert not detector.check(a).duplicate
        assert not detector.check(b).duplicate

    def test_fingerprint_is_case_and_space_insensitive(self):
        detector = DuplicateDetector()
        a = _job("1", "https://x.io/1", title="Software Engineer", company="Acme Pte Ltd", location="Singapore")
        b = _job("2", "https://x.io/2", title="  software engineer ", company="acme pte ltd", location="Singapore")
        assert not detector.check(a).duplicate
        assert detector.check(b).duplicate

    def test_first_occurrence_wins(self):
        detector = DuplicateDetector()
        a = _job("1", "https://x.io/1")
        b = _job("2", "https://x.io/2", title="Software Engineer")  # same fingerprint
        detector.check(a)
        detector.check(b)
        detector.check(_job("3", "https://x.io/3", title="Software Engineer"))
        assert detector.check(_job("4", "https://x.io/4", title="Software Engineer")).duplicate

    def test_debug_trail(self):
        detector = DuplicateDetector(debug=True)
        a = _job("1", "https://x.io/1")
        b = _job("2", "https://x.io/2")
        detector.check(a)
        detector.check(b)
        assert detector.decisions == [("linkedin:1", "accepted"), ("linkedin:2", "duplicate_fingerprint")]