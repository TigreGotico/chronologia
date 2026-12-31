"""clause_reminder.voc and clause_request_topic.voc: each language that has reminder
words has the topic words that belong to them."""
import pytest

from chronologia.extract.loader import load_lang_spec

LANGS = "en de pt ru uk sv nb nn da cs hr es fr it nl pl".split()


@pytest.mark.parametrize("lang", LANGS)
def test_a_language_with_reminder_words_has_topic_words(lang):
    spec = load_lang_spec(lang)
    assert spec.reminders and spec.request_topics
    assert spec.reminders.isdisjoint(spec.request_topics)


@pytest.mark.parametrize("lang, reminder, topic", [
    ("en", "remind", "about"), ("de", "erinnere", "an"), ("pt", "lembra", "da"),
    ("ru", "напомни", "о"), ("uk", "нагадай", "про"), ("sv", "påminn", "om"),
    ("nb", "minn", "på"), ("nn", "minn", "på"), ("da", "mind", "om"),
    ("cs", "připomeň", "že"), ("hr", "podsjeti", "na")])
def test_the_words_of_a_request(lang, reminder, topic):
    spec = load_lang_spec(lang)
    assert reminder in spec.reminders and topic in spec.request_topics
