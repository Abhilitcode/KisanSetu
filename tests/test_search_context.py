"""Search context indicator (app.py): language, crop and topic shown above the results.

Pure-function tests, no Streamlit session and no network. The AppTest checks of
the rendered indicator are in test_app.py.
"""

import pytest

import app as ui


# --- Query language: the selected language, confirmed by the question's script ---

@pytest.mark.parametrize("query, selected, expected", [
    ("How to control stem fly in soybean?", "en", "en"),
    ("सोयाबीन में तना मक्खी का नियंत्रण कैसे करें?", "hi", "hi"),
    ("सोयाबीनवरील खोडमाशीचे नियंत्रण कसे करावे?", "mr", "mr"),
    ("गेहूं में NPK की मात्रा", "hi", "hi"),  # A few Latin letters do not overturn a Devanagari question
])
def test_language_is_the_selected_one_when_the_script_agrees(query, selected, expected):
    assert ui.confirmed_query_language(query, selected) == expected


@pytest.mark.parametrize("query, selected", [
    ("सोयाबीन में तना मक्खी", "en"),  # Devanagari question, English selected
    ("How to control stem fly in soybean?", "hi"),  # Latin question, Hindi selected
    ("How to control stem fly in soybean?", "mr"),
    ("soybean में stem fly control", "hi"),  # Mixed scripts: no clear majority
    ("2024 ?", "en"),  # No letters at all
])
def test_language_is_uncertain_when_the_script_disagrees_or_is_unclear(query, selected):
    assert ui.confirmed_query_language(query, selected) is None


def test_uncertain_language_falls_back_to_english_labels_and_omits_the_language():
    ctx = ui.search_context("सोयाबीन में तना मक्खी", "en", ui.ALL_TOPICS)
    assert ctx.language is None and ctx.display_language == "en"
    markup = ui.search_context_html(ctx)
    assert "Search context" in markup and 'lang="en"' in markup
    assert "Language:" not in markup  # Uncertain values are left out, never guessed
    assert "Crop: <b>Soybean</b>" in markup  # The crop is still detected from the question


def test_display_language_follows_the_question_not_a_previous_choice():
    # Same selected language (Hindi) for both; only the question differs.
    assert ui.search_context("सोयाबीन की खेती", "hi", ui.ALL_TOPICS).display_language == "hi"
    assert ui.search_context("soybean sowing", "hi", ui.ALL_TOPICS).display_language == "en"


# --- Labels in each language ---

def test_english_labels():
    markup = ui.search_context_html(ui.search_context("Stem fly in soybean", "en", "pest_disease"))
    assert 'lang="en"' in markup and "Search context" in markup
    assert "Language: <b>English</b>" in markup
    assert "Crop: <b>Soybean</b>" in markup
    assert "Topic: <b>Pest and Disease Management</b> (selected filter)" in markup
    assert "Not every passage is necessarily about these." in markup


def test_hindi_labels():
    markup = ui.search_context_html(ui.search_context("सोयाबीन में तना मक्खी", "hi", "pest_disease"))
    assert 'lang="hi"' in markup and "खोज का संदर्भ" in markup
    assert "भाषा: <b>हिन्दी</b>" in markup
    assert "फसल: <b>सोयाबीन</b>" in markup
    assert "विषय: <b>कीट एवं रोग प्रबंधन</b> (चुना गया फ़िल्टर)" in markup
    assert "Search context" not in markup and "Language" not in markup


def test_marathi_labels():
    markup = ui.search_context_html(ui.search_context("कापसावरील गुलाबी बोंडअळी", "mr", "pest_disease"))
    assert 'lang="mr"' in markup and "शोध संदर्भ" in markup
    assert "भाषा: <b>मराठी</b>" in markup
    assert "पीक: <b>कापूस</b>" in markup
    assert "विषय: <b>कीड व रोग व्यवस्थापन</b> (निवडलेला फिल्टर)" in markup


def test_approved_wording_corrections():
    # Owner-approved corrections after the language review (2026-12-17).
    from config import settings
    # 1. Hindi name of Hindi matches the language selector and summary chip spelling.
    assert ui.CONTEXT_LANGUAGE_NAMES["hi"]["hi"] == "हिन्दी"
    assert "हिन्दी" in settings.SUPPORTED_LANGUAGES["hi"]
    assert "हिंदी" not in ui.search_context_html(ui.search_context("सोयाबीन की खेती", "hi", ui.ALL_TOPICS))
    # 2. Marathi note wording.
    note = ui.CONTEXT_TEXT["mr"]["note"]
    assert "प्रत्येक उतारा याच विषयाशी संबंधित असेलच असे नाही." in note
    assert "याच विषयी" not in note
    # 3. Marathi display name for Maize (detection is unchanged: the Hindi term मक्का names it).
    markup = ui.search_context_html(ui.search_context("मक्का पिकावरील लष्करी अळीचे नियंत्रण", "mr", ui.ALL_TOPICS))
    assert "पीक: <b>मका</b>" in markup and "Maize" not in markup


def test_every_display_language_has_every_label_language_and_topic():
    from config import settings
    for lang in settings.SUPPORTED_LANGUAGES:
        assert set(ui.CONTEXT_TEXT[lang]) == set(ui.CONTEXT_TEXT["en"])
        assert set(ui.CONTEXT_LANGUAGE_NAMES[lang]) == set(settings.SUPPORTED_LANGUAGES)
        if lang != "en":
            assert set(ui.CONTEXT_TOPIC_NAMES[lang]) == set(settings.CATEGORIES)
    from src.retrieval.crops import CROP_TERMS
    for names in ui.CONTEXT_CROP_NAMES.values():
        assert set(names) <= set(CROP_TERMS)  # Only real crop tags are translated


# --- Crop: reused from crops.py, shown only when detected ---

def test_crop_comes_from_the_retrievers_crop_detection():
    from src.retrieval.crops import detect_crops
    for query in ("Pod borer in chickpea after cotton", "ऊस पिकातील तण", "Fertilizer for finger millet"):
        assert ui.search_context(query, "en", ui.ALL_TOPICS).crops == tuple(sorted(detect_crops(query)))


def test_several_crops_use_the_plural_label():
    markup = ui.search_context_html(ui.search_context("Pod borer in chickpea after cotton", "en", ui.ALL_TOPICS))
    assert "Crops: <b>Chickpea, Cotton</b>" in markup


def test_no_or_ambiguous_crop_is_not_shown():
    # "gram" alone is deliberately not in the crop word list (ambiguous); no crop at all in the second.
    for query in ("Pod borer in gram", "How should pesticides be stored safely?"):
        ctx = ui.search_context(query, "en", ui.ALL_TOPICS)
        assert ctx.crops == ()
        assert "Crop" not in ui.search_context_html(ctx)


def test_crop_without_a_translation_keeps_its_english_name():
    markup = ui.search_context_html(ui.search_context("राळा आणि fonio", "mr", ui.ALL_TOPICS))
    # Mixed scripts make the language uncertain, so labels are English; names come from crops.py tags.
    assert "Crops: <b>Fonio, Foxtail millet</b>" in markup
    markup = ui.search_context_html(ui.search_context("राळा पिकाची लागवड", "mr", ui.ALL_TOPICS))
    assert "पीक: <b>Foxtail millet</b>" in markup  # No reviewed Marathi name in the display table


# --- Topic: only an explicit selection, labelled as such; never inferred ---

def test_all_topics_shows_no_topic_even_if_the_question_names_one():
    ctx = ui.search_context("Pest control in cotton", "en", ui.ALL_TOPICS)
    assert ctx.selected_topic is None
    assert "Topic" not in ui.search_context_html(ctx)


def test_selected_topic_is_labelled_as_a_selected_filter():
    markup = ui.search_context_html(ui.search_context("When to irrigate wheat?", "en", "irrigation"))
    assert "Topic: <b>Irrigation Practices</b> (selected filter)" in markup


def test_nothing_confirmed_renders_nothing():
    assert ui.search_context_html(ui.search_context("2024 ?", "en", ui.ALL_TOPICS)) == ""


def test_values_are_escaped():
    ctx = ui.SearchContext(display_language="en", language="en", crops=("<b>x</b>",), selected_topic=None)
    assert "&lt;b&gt;x&lt;/b&gt;" in ui.search_context_html(ctx)
