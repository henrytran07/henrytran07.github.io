"""Tool-calling loop with a scripted model. Run with: python -m unittest discover tests"""

import json
import unittest
from unittest import mock

from app import agent
from tests.helpers import FakeResponse, text, tool_call, tool_use_failed


def intent_route(prompt, data):
    from app import intent
    return intent.route(prompt, data["routes"], data["projects"])


def run(question, script, page=None, history=()):
    with mock.patch.object(agent.requests, "post", side_effect=script) as upstream:
        answer = agent.respond("test-key", question, list(history), page)
    return answer, upstream


def sent(upstream, index=0):
    return upstream.call_args_list[index].kwargs["json"]


class ToolCallingTests(unittest.TestCase):
    def test_tools_are_declared_with_registry_enums(self):
        specs = {spec["function"]["name"]: spec["function"] for spec in agent.tool_specs()}
        self.assertEqual(
            set(specs),
            {"navigate_to", "scroll_to", "open_project", "open_publication", "show_link",
             "get_coursework", "get_skills", "get_experience", "get_projects", "get_research"},
        )
        routes = agent.registry()
        for name, key, kind in [("navigate_to", "page_id", "page"), ("scroll_to", "section_id", "section"),
                                ("open_project", "project_id", "project"), ("open_publication", "publication_id", "publication")]:
            enum = specs[name]["parameters"]["properties"][key]["enum"]
            self.assertTrue(enum)
            self.assertTrue(all(routes[item]["kind"] == kind for item in enum))
        links = specs["show_link"]["parameters"]["properties"]["link_id"]["enum"]
        self.assertTrue(all(routes[item]["kind"] in ("file", "external") for item in links))

    def test_navigation_tool_becomes_an_action(self):
        answer, upstream = run("I'd love to see where he lists his education", [tool_call("navigate_to", {"page_id": "cv"})])
        self.assertEqual(answer["action"], {"type": "navigate", "target": "cv"})
        self.assertEqual(answer["message"], "Taking you to Henry's CV.")
        self.assertEqual(answer["reply"], answer["message"])
        self.assertEqual(upstream.call_count, 1)
        self.assertEqual(sent(upstream)["tool_choice"], "auto")

    def test_each_action_tool_maps_to_its_type(self):
        cases = [
            ("scroll_to", {"section_id": "skills"}, {"type": "scroll", "target": "skills"}),
            ("open_project", {"project_id": "chess-game"}, {"type": "open_project", "target": "chess-game"}),
            ("open_publication", {"publication_id": "before-you-scale"}, {"type": "open_publication", "target": "before-you-scale"}),
        ]
        for name, arguments, expected in cases:
            answer, _ = run("please show me that one", [tool_call(name, arguments)])
            self.assertEqual(answer["action"], expected, name)

    def test_invalid_targets_never_become_actions(self):
        hostile = [
            ("navigate_to", {"page_id": "https://evil.example"}),
            ("navigate_to", {"page_id": "javascript:alert(1)"}),
            ("navigate_to", {"page_id": "//evil.example"}),
            ("navigate_to", {"page_id": "skills"}),
            ("navigate_to", {"url": "https://evil.example"}),
            ("scroll_to", {"section_id": "cv"}),
            ("open_project", {"project_id": "../../admin"}),
            ("open_publication", {"publication_id": 42}),
            ("navigate_to", {}),
        ]
        for name, arguments in hostile:
            answer, upstream = run("take me there", [tool_call(name, arguments), text("Which page do you mean?")])
            self.assertIsNone(answer["action"], (name, arguments))
            self.assertEqual(answer["message"], "Which page do you mean?")
            tool_message = sent(upstream, 1)["messages"][-1]
            self.assertEqual(tool_message["role"], "tool")
            self.assertIn("Not a valid", tool_message["content"])

    def test_unsupported_tool_is_refused(self):
        answer, upstream = run("open the admin panel", [tool_call("run_javascript", {"code": "alert(1)"}), text("I can't do that.")])
        self.assertIsNone(answer["action"])
        self.assertIn("Unsupported tool", sent(upstream, 1)["messages"][-1]["content"])

    def test_action_on_an_informational_question_is_only_offered(self):
        answer, _ = run("What is Henry's CV like?", [tool_call("navigate_to", {"page_id": "cv"})])
        self.assertIsNone(answer["action"])
        self.assertEqual(answer["cards"][0], "cv")
        self.assertIn("CV", answer["message"])

    def test_coursework_question_is_answered_without_navigation(self):
        answer, upstream = run("What courses has Henry taken?", [text("In Fall 2026 he completed ECE 102, ECE 2 and ECE 3.")])
        system = sent(upstream)["messages"][0]["content"]
        for expected in ["ECE 102", "Systems and Signals", "ECE 2", "Physics for Electrical Engineers",
                         "ECE 3", "Introduction to Electrical Engineering", "Fall 2026"]:
            self.assertIn(expected, system)
        self.assertIsNone(answer["action"])
        self.assertEqual(answer["cards"], ["coursework"])
        self.assertIn("ECE 102", answer["message"])

    def test_data_tool_round_trip(self):
        answer, upstream = run("give me the rundown on him", [tool_call("get_skills", {}), text("He works mainly in Python and C++.")])
        self.assertEqual(upstream.call_count, 2)
        tool_message = sent(upstream, 1)["messages"][-1]
        self.assertEqual(tool_message["role"], "tool")
        self.assertIn("PyTorch", tool_message["content"])
        self.assertEqual(sent(upstream, 1)["messages"][-2]["tool_calls"][0]["function"]["name"], "get_skills")
        self.assertEqual(answer["message"], "He works mainly in Python and C++.")
        self.assertEqual(answer["cards"], ["skills"])
        self.assertIsNone(answer["action"])

    def test_project_and_research_tools_attach_cards(self):
        answer, _ = run("anything fun he made?", [tool_call("get_projects", {"project_id": "sigma-4-guitar"}), text("He built an electronic guitar.")])
        self.assertEqual(answer["cards"], ["sigma-4-guitar"])
        answer, _ = run("tell me more", [tool_call("get_research", {}), text("He co-authored a paper.")])
        self.assertEqual(answer["cards"], ["before-you-scale"])

    def test_outside_links_are_cards_not_actions(self):
        answer, _ = run("open his linkedin for me", [tool_call("show_link", {"link_id": "linkedin"})])
        self.assertIsNone(answer["action"])
        self.assertEqual(answer["cards"], ["linkedin"])
        self.assertEqual(answer["message"], "Here's Henry's LinkedIn.")
        answer, _ = run("show the link", [tool_call("show_link", {"link_id": "https://evil.example"}), text("Which link?")])
        self.assertEqual(answer["cards"], [])

    def test_rejected_tool_call_is_recovered(self):
        failed = json.dumps({"name": "open_project", "arguments": {"project_id": "chess-game"}})
        answer, _ = run("show me that chess thing he made", [tool_use_failed(failed)])
        self.assertEqual(answer["action"], {"type": "open_project", "target": "chess-game"})
        tagged = '<function=scroll_to>{"section_id": "contact"}'
        answer, _ = run("bring me to where I can reach him", [tool_use_failed(tagged)])
        self.assertEqual(answer["action"], {"type": "scroll", "target": "contact"})

    def test_unrecoverable_tool_failure_falls_back_to_plain_answer(self):
        answer, upstream = run("who is he", [tool_use_failed("import os"), text("Henry is a UCLA student.")])
        self.assertEqual(answer["source"], "fallback")
        self.assertEqual(answer["message"], "Henry is a UCLA student.")
        self.assertIsNone(answer["action"])
        fallback = sent(upstream, 1)
        self.assertNotIn("tools", fallback)
        self.assertIn("ECE 102", fallback["messages"][0]["content"])
        self.assertIn("Before You Scale", fallback["messages"][0]["content"])

    def test_empty_model_reply_falls_back(self):
        answer, upstream = run("hmm", [text(""), text("How can I help?")])
        self.assertEqual(answer["message"], "How can I help?")
        self.assertEqual(upstream.call_count, 2)

    def test_upstream_failures_raise(self):
        for response, kind in [(FakeResponse(status_code=429), "busy"), (FakeResponse(status_code=500), "error")]:
            script = [response, response]
            with mock.patch.object(agent.requests, "post", side_effect=script):
                with self.assertRaises(agent.Upstream) as raised:
                    agent.respond("test-key", "hi there", [], None)
            self.assertEqual(raised.exception.kind, kind)
        with mock.patch.object(agent.requests, "post", side_effect=agent.requests.Timeout()):
            with self.assertRaises(agent.Upstream) as raised:
                agent.respond("test-key", "hi there", [], None)
        self.assertEqual(raised.exception.kind, "timeout")

    def test_tool_rounds_are_bounded(self):
        script = [tool_call("get_skills", {}, f"call_{index}") for index in range(agent.MAX_ROUNDS)] + [text("He knows Python.")]
        answer, upstream = run("go on", script)
        self.assertEqual(upstream.call_count, agent.MAX_ROUNDS + 1)
        self.assertEqual(answer["message"], "He knows Python.")

    def test_page_context_and_history_reach_the_model(self):
        history = [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello!"}]
        _, upstream = run("and then?", [text("Sure.")], page="cv", history=history)
        messages = sent(upstream)["messages"]
        self.assertIn("The visitor is on: CV", messages[0]["content"])
        self.assertEqual([m["role"] for m in messages], ["system", "user", "assistant", "user"])

    def test_suggestions_are_fixed_strings_and_skip_the_question(self):
        answer, _ = run("What research has Henry done?", [text("He co-authored a paper.")])
        self.assertTrue(1 <= len(answer["suggestions"]) <= 3)
        known = {prompt for prompts in agent.SUGGESTIONS.values() for prompt in prompts}
        self.assertTrue(set(answer["suggestions"]) <= known)
        self.assertNotIn("What research has Henry done?", answer["suggestions"])

    def test_suggestions_never_point_at_the_current_page(self):
        answer, _ = run("What courses has Henry taken?", [text("ECE 102, ECE 2 and ECE 3.")], page="cv")
        self.assertNotIn("Take me to Henry's CV.", answer["suggestions"])
        answer, _ = run("hello there", [text("Hi!")], page="home")
        self.assertNotIn("Take me back home.", answer["suggestions"])

    def test_navigation_suggestions_resolve_without_the_model(self):
        from app.site import content
        data = content()
        openers = ("take me", "open", "explore", "show me henry's resume")
        for prompts in agent.SUGGESTIONS.values():
            for prompt in prompts:
                if prompt.lower().startswith(openers):
                    self.assertIsNotNone(intent_route(prompt, data), prompt)

    def test_knowledge_base_matches_the_site(self):
        from app import knowledge
        from app.site import content
        facts = knowledge.facts()
        self.assertEqual(facts["personal"]["introduction"], content()["site"]["intro"])
        codes = [course["code"] for term in facts["coursework"]["terms"] for course in term["courses"]]
        self.assertEqual(codes, ["ECE 102", "ECE 2", "ECE 3"])
        self.assertEqual(facts["coursework"]["terms"][0]["term"], "Fall 2026")
        profile = knowledge.full_profile().lower()
        self.assertNotIn("gpa:", profile)
        self.assertNotIn("grade:", profile)
        self.assertEqual({item["id"] for item in facts["destinations"]}, set(content()["routes"]))


if __name__ == "__main__":
    unittest.main()
