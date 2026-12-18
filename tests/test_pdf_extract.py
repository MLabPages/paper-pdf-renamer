from pathlib import Path

from paper_pdf_renamer.pdf_extract import (
    _extract_bibliographic_hints,
    _guess_title_and_authors,
    _legacy_elsevier_cover,
    _layout_title,
    _visible_doi,
    detect_document_language,
    extract_pdf,
    has_translation_marker,
    normalize_doi,
)


def test_legacy_elsevier_cover_requires_explicit_pii_and_citation():
    embedded = "PII: 0010-0285(75)90024-9"
    cover = (
        "COGNITIVE PSYCHOLOGY 7, 573-605 (1975)\n\n"
        "Family Resemblances: Studies in the Internal\nStructure of Categories\n\n"
        "ELEANOR ROSCH AND CAROLYN B. MERVIS\nUniversity of California, Berkeley\n\n"
        "Six experiments explored the hypothesis."
    )
    assert _legacy_elsevier_cover(embedded, cover) == (
        "10.1016/0010-0285(75)90024-9",
        "Family Resemblances: Studies in the Internal Structure of Categories",
        ("ELEANOR ROSCH", "CAROLYN B. MERVIS"), 1975, "7", "573-605",
    )
    assert _legacy_elsevier_cover(embedded.removeprefix("PII: "), cover) is None
    assert _legacy_elsevier_cover(embedded, cover.replace("573-605", "573")) is None


def test_normalize_doi():
    assert normalize_doi("https://doi.org/10.1000/ABC.123).") == "10.1000/abc.123"
    assert normalize_doi("10.3389/fpsyg.2021.722108)/s/uri") == "10.3389/fpsyg.2021.722108"
    assert normalize_doi("not a doi") is None


def test_visible_doi_recovers_spaces_only_in_labeled_span():
    def page(text):
        return {"blocks": [{"lines": [{"spans": [{"text": text}]}]}]}

    assert _visible_doi([page("d oi 10.2478 / nim mir-2026- 0004")]) == "10.2478/nimmir-2026-0004"
    assert _visible_doi([page("We discuss 10.2478 / unrelated prose")]) is None


def test_layout_title_joins_detached_magazine_subtitle_without_body():
    def block(text, size, bbox):
        return {"type": 0, "bbox": bbox, "lines": [{"spans": [{"text": text, "size": size}]}]}

    page = {"height": 842, "blocks": [
        block("Your Next Respondent Might Be an LLM", 55, (42, 162, 397, 341)),
        block("Guidelines for Using Silicon Samples in Marketing Research", 31, (46, 441, 231, 616)),
        block("Silicon samples: what they are and how they work", 11, (42, 620, 500, 680)),
    ]}
    assert _layout_title([page]) == (
        "Your Next Respondent Might Be an LLM Guidelines for Using Silicon Samples in Marketing Research"
    )


def test_layout_title_uses_prominent_heading_and_joins_wrapped_blocks():
    page = {
        "height": 800,
        "blocks": [
            {"type": 0, "bbox": (50, 30, 500, 45), "lines": [{"spans": [{"text": "Journal of Service Management", "size": 9}]}]},
            {"type": 0, "bbox": (100, 80, 450, 105), "lines": [{"spans": [{"text": "Measuring customer experience in", "size": 21}]}]},
            {"type": 0, "bbox": (120, 106, 430, 130), "lines": [{"spans": [{"text": "physical retail environments", "size": 21}]}]},
            {"type": 0, "bbox": (100, 150, 450, 170), "lines": [{"spans": [{"text": "Juan Carlos Bustamante", "size": 12}]}]},
            {"type": 0, "bbox": (100, 250, 450, 500), "lines": [{"spans": [{"text": "Abstract This long paragraph is body text and must not become the title. " * 4, "size": 9}]}]},
        ],
    }
    assert _layout_title([page]) == "Measuring customer experience in physical retail environments"


def test_layout_title_ignores_drop_cap_merged_into_epigraph():
    # JCR (Peck & Shu 2009): the body's drop cap "I" shares a block with the
    # Star Trek epigraph and is larger than the real title.
    page = {
        "height": 792,
        "blocks": [
            {"type": 0, "bbox": (54, 90, 469, 142), "lines": [{"spans": [{"text": "The Effect of Mere Touch on Perceived Ownership", "size": 23.9}]}]},
            {"type": 0, "bbox": (54, 164, 176, 193), "lines": [{"spans": [{"text": "JOANN PECK SUZANNE B. SHU *", "size": 13.9}]}]},
            {"type": 0, "bbox": (54, 439, 207, 481), "lines": [
                {"spans": [{"text": "(From Star Trek: First Contact )", "size": 9.0}]},
                {"spans": [{"text": "I", "size": 29.9}]},
            ]},
        ],
    }
    assert _layout_title([page]) == "The Effect of Mere Touch on Perceived Ownership"


def test_layout_title_ignores_large_article_in_press_watermark():
    page = {
        "height": 800,
        "blocks": [
            {"type": 0, "bbox": (170, 280, 410, 530), "lines": [{"spans": [{"text": "ARTICLE IN PRESS", "size": 30}]}]},
            {"type": 0, "bbox": (45, 150, 540, 250), "lines": [{"spans": [{"text": "From movement to motor behavior: epistemology of embodied knowledge and the limits of its digital representation", "size": 28}]}]},
        ],
    }
    assert _layout_title([page]).startswith("From movement to motor behavior")


def test_layout_title_joins_smaller_subtitle_blocks():
    page = {
        "height": 800,
        "blocks": [
            {"type": 0, "bbox": (50, 100, 300, 120), "lines": [{"spans": [{"text": "Domestic Robot Ecology", "size": 16}]}]},
            {"type": 0, "bbox": (50, 140, 500, 160), "lines": [{"spans": [{"text": "An Initial Framework to Unpack Long-Term Acceptance of Robots at Home", "size": 12}]}]},
            {"type": 0, "bbox": (50, 180, 350, 200), "lines": [{"spans": [{"text": "JaYoung Sung Rebecca E. Grinter Henrik I. Christensen", "size": 11}]}]},
            {"type": 0, "bbox": (50, 205, 350, 225), "lines": [{"spans": [{"text": "School of Interactive Computing Georgia Institute of Technology", "size": 11}]}]},
        ],
    }
    assert _layout_title([page]) == (
        "Domestic Robot Ecology An Initial Framework to Unpack Long-Term Acceptance of Robots at Home"
    )


def test_export_filename_is_not_used_as_embedded_title():
    from paper_pdf_renamer.pdf_extract import _usable_embedded_title

    assert _usable_embedded_title("peerj-13063 1..22") is None


def test_visible_doi_uses_span_before_adjacent_heading_is_merged():
    page = {
        "blocks": [{
            "lines": [{"spans": [
                {"text": "https://doi.org/10.1057/s41599-026-08704-9"},
                {"text": "Article in Press"},
            ]}],
        }],
    }
    assert _visible_doi([page]) == "10.1057/s41599-026-08704-9"


def test_doi_is_detected_without_pymupdf(tmp_path: Path):
    path = tmp_path / "paper.pdf"
    path.write_bytes(b"%PDF-1.4\n/Subject (doi: 10.1234/test.paper)\n")
    evidence = extract_pdf(path)
    assert evidence.doi == "10.1234/test.paper"


def test_wrapped_title_and_affiliated_author_line_are_recovered():
    text = """
    Robot Continuity across Embodiments: Portability, Identity and
    Migration of Robotic Systems
    Weston Laity1, Patrick Holthaus2, Kerstin Haring1
    Abstract—This paper explores robot identity.
    """
    title, authors = _guess_title_and_authors(text)
    assert title == "Robot Continuity across Embodiments: Portability, Identity and Migration of Robotic Systems"
    assert authors == ("Weston Laity1", "Patrick Holthaus2", "Kerstin Haring1")


def test_title_parser_stops_before_visible_author_profile_lines():
    text = """
    Brand experiences in service
    organizations: Exploring the
    individual effects of brand
    experience dimensions
    Received (in revised form): 19th March 2012
    Herbjørn Nysveen
    is a Professor in marketing at Norwegian School of Economics.
    ABSTRACT Brand experience has been conceptualized.
    """
    title, authors = _guess_title_and_authors(text)
    assert title == "Brand experiences in service organizations: Exploring the individual effects of brand experience dimensions"
    assert authors == ("Herbjørn Nysveen",)


def test_question_title_with_uppercase_authors_is_recovered():
    text = """
    Do Reverse-Worded Items Confound Measures
    in Cross-Cultural Consumer Research? The
    Case of the Material Values Scale
    NANCY WONG
    ARIC RINDFLEISCH
    JAMES E. BURROUGHS*
    Most measures of consumer behavior have been developed.
    """
    title, authors = _guess_title_and_authors(text)
    assert title == "Do Reverse-Worded Items Confound Measures in Cross-Cultural Consumer Research? The Case of the Material Values Scale"
    assert authors[0] == "NANCY WONG"


def test_bibliographic_hints_can_use_filename_fingerprint():
    assert _extract_bibliographic_hints("", Path("30-1-72.pdf")) == ("30", "1", "72")


def test_title_is_recovered_after_publisher_sidebar_and_citation():
    text = """
    royalsocietypublishing.org/journal/rstb
    Research
    Cite this article: Prescott TJ, Camilleri D,
    Martinez-Hernandez U, Damianou A, Lawrence ND. 2019 Memory and mental time travel in
    humans and social robots. Phil. Trans. R. Soc. B
    http://dx.doi.org/10.1098/rstb.2018.0025
    Memory and mental time travel in
    humans and social robots
    Tony J. Prescott1, Daniel Camilleri1, Uriel Martinez-Hernandez2,
    Andreas Damianou3 and Neil D. Lawrence3
    Abstract—This paper describes social robot memory.
    """
    title, authors = _guess_title_and_authors(text)
    assert title == "Memory and mental time travel in humans and social robots"
    assert authors[0].startswith("Tony J. Prescott")


def test_title_at_end_of_two_column_page_is_recovered():
    text = """
    Abstract—This paper examines participants’ experiences of interacting with a robotic companion.
    The study describes agent migration and identity retention.
    W. C. Ho was with the School of Computer Science, University of Hertfordshire.
    Prototyping Realistic Long-term Human-Robot Interaction for the
    Study of Agent Migration
    K. L. Koay, D. S. Syrdal, W. C. Ho, and K. Dautenhahn, Senior Member, IEEE
    """
    title, authors = _guess_title_and_authors(text)
    assert title == "Prototyping Realistic Long-term Human-Robot Interaction for the Study of Agent Migration"
    assert authors[0].startswith("K. L. Koay")


def test_title_after_chapter_cover_is_recovered():
    text = """
    PART IV
    EAST AND SOUTH EAST ASIA
    Downloaded from academic.oup.com/book/46567/chapter/408130483
    19
    Engineering Robots with Heart
    in Japan
    The Politics of Cultural Difference in Artificial
    Emotional Intelligence
    Hirofumi Katsuno and Daniel White
    19.1 Introduction
    While the concept of artificial intelligence has often emphasized cognition.
    """
    title, authors = _guess_title_and_authors(text)
    assert title == "Engineering Robots with Heart in Japan The Politics of Cultural Difference in Artificial Emotional Intelligence"
    assert authors == ("Hirofumi Katsuno", "Daniel White")


def test_translation_markers_only_match_explicit_filename_edges():
    assert has_translation_marker("[ja] paper.pdf")
    assert has_translation_marker("paper_ja.pdf")
    assert has_translation_marker("paper_日本語訳.pdf")
    assert not has_translation_marker(
        "Cross-Cultural Differences ... Japanese Actions and Feelings.pdf"
    )
    assert not has_translation_marker("Translation and Validation of a Scale.pdf")
    assert not has_translation_marker("translated scale.pdf")
    assert not has_translation_marker("japan-paper.pdf")


def test_translation_marker_removal_uses_the_same_explicit_marker_rules():
    assert has_translation_marker("[ja] paper.pdf")
    assert has_translation_marker("paper_日本語訳.pdf")
    assert not has_translation_marker("Translation and Validation of a Scale.pdf")
    assert detect_document_language("日本語の文章。" * 100 + " English") == "ja"
