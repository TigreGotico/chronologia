"""clause_reminder.voc and clause_request_topic.voc: each language that has reminder
words has the topic words that belong to them."""
import pytest

from chronologia.extract.loader import load_lang_spec

LANGS = "en de pt ru uk sv nb nn da cs hr es fr it nl pl".split()


@pytest.mark.parametrize("lang", LANGS)
def test_a_language_with_reminder_words_has_topic_words(lang):
    spec = load_lang_spec(lang)
    assert spec.reminders and spec.request_topics | spec.request_deeds
    assert spec.reminders.isdisjoint(spec.request_topics | spec.request_deeds)
    assert spec.request_topics.isdisjoint(spec.request_deeds)


@pytest.mark.parametrize("lang, reminder, topic", [
    ("en", "remind", "about"), ("de", "erinnere", "an"), ("pt", "lembra", "da"),
    ("ru", "напомни", "о"), ("uk", "нагадай", "про"), ("sv", "påminn", "om"),
    ("nb", "minn", "på"), ("nn", "minn", "på"), ("da", "mind", "om"),
    ("cs", "připomeň", "o"), ("hr", "podsjeti", "na")])
def test_the_words_of_a_request(lang, reminder, topic):
    spec = load_lang_spec(lang)
    assert reminder in spec.reminders and topic in spec.request_topics


@pytest.mark.parametrize("lang, word", [
    ("pt", "de"), ("hr", "da"), ("sv", "att"), ("nb", "at"), ("nn", "at"), ("cs", "že"),
    ("ru", "что"), ("uk", "що")])
def test_the_words_of_something_to_do(lang, word):
    assert word in load_lang_spec(lang).request_deeds


@pytest.mark.parametrize("lang, phrase", [
    ("en", "because of"), ("de", "wegen"), ("pt", "a não ser que"), ("ru", "из-за")])
def test_the_words_of_limit_or_cause(lang, phrase):
    assert phrase in load_lang_spec(lang).reminder_bounds
