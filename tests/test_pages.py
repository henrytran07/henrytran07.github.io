"""Content checks on the rendered pages and the CV PDF. Run with: python -m unittest discover tests"""

import re
import unittest

from app.routes import NAV
from app.site import BASE, content, pages, render
from build_static import sitemap


def rendered(path):
    return render(next(page for page in pages() if page["path"] == path))


class HomeTests(unittest.TestCase):
    def setUp(self):
        self.home = rendered("/")

    def section(self, section_id):
        match = re.search(rf'<section class="section" id="{section_id}".*?</section>', self.home, re.DOTALL)
        self.assertIsNotNone(match, section_id)
        return match.group(0)

    def test_navigation_items(self):
        labels = re.findall(r'<a class="nav__link"[^>]*>([^<]+)</a>', self.home)
        self.assertEqual(labels, ["Home", "About", "Experience", "Projects", "CV", "Contact"])
        self.assertNotIn("research", NAV)

    def test_about_is_compact(self):
        about = self.section("about")
        for gone in ["What draws me in", "So far that has meant", "I'm studying", "looking for internships"]:
            self.assertNotIn(gone, about)
        self.assertNotIn("<p>", about)
        self.assertEqual(
            re.findall(r'<h3 class="about__title">([^<]+)</h3>', about),
            ["Education", "Areas of interest", "Outside of engineering", "Professional documents"],
        )
        for expected in ["UCLA, expected 2028", "A.A. Mathematics", "Mount San Antonio College, 2026",
                         "Robotics and Embedded Systems", "Exploring matcha spots", "View resume", "View CV"]:
            self.assertIn(expected, about)

    def test_one_combined_experience_section(self):
        self.assertEqual(re.findall(r'<section class="section" id="([a-z]+)"', self.home),
                         ["about", "experience", "projects", "skills", "contact"])
        section = self.section("experience")
        self.assertIn("Experience &amp; Research", section)
        self.assertEqual(section.count('id="research"'), 1)
        self.assertIn("Machine Learning Researcher", section)
        self.assertIn("Team Lead Programmer", section)

    def test_research_content_appears_once(self):
        research = content()["research"]
        for sentence in [*research["contributions"], research["summary"]]:
            self.assertEqual(self.home.count(sentence.replace("'", "&#39;")), 1, sentence[:40])
        self.assertEqual(self.home.count("0.61 → 0.74"), 1)
        self.assertEqual(self.home.count("6,505"), 1)
        for link in research["links"]:
            self.assertIn(link["href"], self.home)
        self.assertIn('href="/before-you-scale/"', self.home)

    def test_both_entries_share_one_structure(self):
        section = self.section("experience")
        self.assertEqual(section.count('<h4 class="entry__label">My contributions</h4>'), 2)
        self.assertEqual(section.count('class="entry__label"'), 4)
        self.assertEqual(section.count('aria-label="Technologies"'), 2)


class CvDocumentTests(unittest.TestCase):
    def test_print_layout_has_a_text_header_and_no_photo(self):
        page = rendered("/cv/print/")
        self.assertNotIn("<img", page)
        self.assertIn("Electrical Engineering Student, UCLA", page)
        for link in ["mailto:henrytran07@ucla.edu", "https://henrytran07.github.io/",
                     "https://github.com/henrytran07", "https://www.linkedin.com/in/henry-tran-8b6025314/"]:
            self.assertIn(f'href="{link}"', page)
        for expected in ["ECE 102", "ECE 2", "ECE 3", "Fall 2026", "Before You Scale", "Budget Tracker", "Vietnamese"]:
            self.assertIn(expected, page)
        self.assertNotIn('href="/', page.split("<main")[1])
        self.assertIn('content="noindex"', page)

    def test_online_cv_keeps_the_photo(self):
        self.assertIn("cv-head__photo", rendered("/cv/"))

    def test_pdf_has_no_embedded_image(self):
        pdf = (BASE / "data/files/Henry_Tran_CV.pdf").read_bytes()
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIsNone(re.search(rb"/Subtype\s*/Image", pdf))
        self.assertTrue((BASE / "data/files/Henry_Tran.pdf").read_bytes().startswith(b"%PDF"))

    def test_print_layout_is_not_in_the_sitemap(self):
        xml = sitemap(pages(), content()["site"]["url"])
        self.assertNotIn("/cv/print/", xml)
        self.assertIn("/cv/</loc>", xml)


if __name__ == "__main__":
    unittest.main()
