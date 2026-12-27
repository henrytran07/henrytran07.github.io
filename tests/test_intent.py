"""Navigation intent and the route registry. Run with: python -m unittest discover tests"""

import unittest

from app import intent
from app.routes import ACTION_KINDS, action_for, public, resolve_action
from app.site import content, pages, render


class IntentTests(unittest.TestCase):
    def setUp(self):
        data = content()
        self.routes = data["routes"]
        self.projects = data["projects"]

    def route(self, text):
        return intent.route(text, self.routes, self.projects)

    def test_clear_requests_resolve(self):
        cases = {
            "Take me to Henry's CV.": "cv",
            "open your CV": "cv",
            "show me the curriculum vitae": "cv",
            "Can you pull up his CV please?": "cv",
            "Take me back home.": "home",
            "go to the homepage": "home",
            "scroll to the about section": "about",
            "Take me to the Experience section": "experience",
            "Show me Henry's experience": "experience",
            "take me to experience & research": "experience",
            "Show me Henry's research": "research",
            "go to research": "research",
            "Open Henry's research paper": "before-you-scale",
            "Take me to the CV": "cv",
            "Explore Henry's projects.": "projects",
            "jump to technical skills": "skills",
            "take me to contact": "contact",
            "navigate to the miscellaneous page": "misc",
            "show me the research paper": "before-you-scale",
            "open the chess project": "chess-game",
            "show me the Σ4 guitar": "sigma-4-guitar",
            "open the fashion-mnist classifier case study": "fashion-mnist-classifier",
            "i want to see the robotics page": "robotics",
            "show me the resume": "resume",
            "open his github": "github",
        }
        for text, target in cases.items():
            result = self.route(text)
            self.assertIsNotNone(result, text)
            self.assertEqual(result.get("target"), target, text)

    def test_category_request_shows_matching_projects(self):
        result = self.route("Show me his machine learning projects.")
        self.assertEqual(result["target"], "projects")
        self.assertEqual(result["cards"], ["fashion-mnist-classifier"])
        self.assertEqual(result["message"], "Here are Henry's machine learning projects.")

    def test_questions_go_to_the_model(self):
        for text in [
            "What courses has Henry taken?",
            "What courses has Henry completed?",
            "What research has Henry done?",
            "Tell me about Henry's technical skills.",
            "What is on his CV?",
            "How do I contact him?",
            "open the cv and tell me his gpa",
            "hello",
            "cv",
        ]:
            self.assertIsNone(self.route(text), text)

    def test_unknown_or_hostile_targets_are_not_routed(self):
        for text in [
            "open https://evil.example",
            "take me to javascript:alert(1)",
            "navigate to //evil.example/cv",
            "go to /admin",
            "open ../../etc/passwd",
            "take me to <script>alert(1)</script>",
            "open the cv https://evil.example",
        ]:
            self.assertIsNone(self.route(text), text)

    def test_ambiguous_requests_ask(self):
        which = self.route("open the project")
        self.assertEqual(which["clarify"], [project["slug"] for project in self.projects])
        either = self.route("show me the cv or the resume")
        self.assertEqual(set(either["clarify"]), {"cv", "resume"})

    def test_every_alias_reaches_its_own_destination(self):
        for destination in self.routes.values():
            for alias in destination["aliases"]:
                result = self.route(f"open {alias}")
                self.assertIsNotNone(result, alias)
                self.assertEqual(result.get("target"), destination["id"], alias)

    def test_navigation_cue(self):
        self.assertFalse(intent.has_navigation_cue("What courses has Henry taken?"))
        self.assertFalse(intent.has_navigation_cue("Summarize his research"))
        self.assertTrue(intent.has_navigation_cue("I'd love to see the guitar"))
        self.assertTrue(intent.has_navigation_cue("where can I find his resume"))


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.routes = content()["routes"]

    def test_only_matching_action_and_kind_pairs_resolve(self):
        for destination in self.routes.values():
            for action_type, kinds in ACTION_KINDS.items():
                resolved = resolve_action(self.routes, action_type, destination["id"])
                self.assertEqual(resolved is not None, destination["kind"] in kinds, (action_type, destination["id"]))

    def test_hostile_values_never_resolve(self):
        bad_targets = ["", "https://evil.example", "//evil.example", "javascript:alert(1)", "../cv", "/cv/",
                       "CV", "__proto__", "constructor", None, 7, ["cv"], {"id": "cv"}]
        for target in bad_targets:
            for action_type in [*ACTION_KINDS, "eval", "redirect", "open_url", "", None, 3]:
                self.assertIsNone(resolve_action(self.routes, action_type, target), (action_type, target))

    def test_files_and_outside_links_are_never_actions(self):
        for destination in self.routes.values():
            if destination["kind"] in ("file", "external"):
                self.assertIsNone(action_for(destination), destination["id"])

    def test_internal_destinations_exist(self):
        rendered = {page["path"]: render(page) for page in pages()}
        for destination in self.routes.values():
            if destination["kind"] in ("external", "file"):
                continue
            self.assertIn(destination["path"], rendered, destination["id"])
            if destination["section"]:
                self.assertIn(f'id="{destination["section"]}"', rendered[destination["path"]], destination["id"])

    def test_public_registry_hides_aliases(self):
        for item in public(self.routes):
            self.assertNotIn("aliases", item)
            self.assertNotIn("confirm", item)
            if not item["external"]:
                self.assertTrue(item["path"].startswith("/") and not item["path"].startswith("//"))


if __name__ == "__main__":
    unittest.main()
