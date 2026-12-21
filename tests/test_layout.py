"""The layout of the fixed-layout styles (wholesome, deagzzz): Claude sees a facecam over gameplay -> the cam on top and the game
below for the whole clip; no facecam -> the clip on its own; camera only -> one full picture. Never changes mid-clip."""
import unittest

from sclip import render, styles
from sclip import ending

WH = styles.get("wholesome")
# what the face analysis said: a steady face (it can be a game character's) -> it would stack
HAAR_STACK = {"fw": 1920, "fh": 1080, "layout": "stack", "cam_union": (0, 0, 400, 300), "face": (80, 80)}
HAAR_FULL = {"fw": 1920, "fh": 1080, "layout": "full", "why": "no steady face: game crop"}
CAM = {"cam": [0.0, 0.0, 0.25, 0.3], "game": [0, 0, 1, 1], "avoid": [], "cam_kind": "box"}
NO_CAM = {"cam": None, "game": [0, 0, 1, 1], "avoid": [], "cam_kind": "box"}
CAM_ONLY = {"cam": [0, 0, 1, 1], "game": None, "avoid": [], "cam_kind": "fullscreen"}


class FixedLayout(unittest.TestCase):
    def test_wholesome_is_fixed(self):
        self.assertTrue(WH.get("fixed_layout"))

    def test_facecam_and_gameplay_stack(self):
        for haar in (HAAR_STACK, HAAR_FULL):
            self.assertEqual(render.choose_layout(haar, CAM, WH)[1], "stack")

    def test_no_facecam_is_the_clip_on_its_own(self):
        info, layout = render.choose_layout(HAAR_STACK, NO_CAM, WH)
        self.assertEqual(layout, "full")
        self.assertIn("no facecam", info["why"])

    def test_camera_only_is_one_picture(self):
        self.assertEqual(render.choose_layout(HAAR_STACK, CAM_ONLY, WH)[1], "full")

    def test_face_analysis_only_when_claude_could_not_look(self):
        self.assertEqual(render.choose_layout(HAAR_STACK, None, WH)[1], "stack")
        self.assertEqual(render.choose_layout(HAAR_FULL, None, WH)[1], "full")

    def test_your_pick_in_the_editor_wins(self):
        self.assertEqual(render.choose_layout(HAAR_STACK, CAM, WH, "full")[1], "full")
        self.assertEqual(render.choose_layout(HAAR_FULL, NO_CAM, WH, "full")[1], "full")

    def test_styles_without_the_rule_keep_the_old_guess(self):
        self.assertEqual(render.choose_layout(HAAR_STACK, NO_CAM, styles.get("punch"))[1], "stack")

    def test_every_fixed_style_follows_the_rule(self):
        for name in ("wholesome", "deagzzz"):
            st = styles.get(name)
            self.assertTrue(st.get("fixed_layout"), name)
            self.assertEqual(render.choose_layout(HAAR_FULL, CAM, st)[1], "stack", name)
            self.assertEqual(render.choose_layout(HAAR_STACK, NO_CAM, st)[1], "full", name)
            self.assertEqual(render.choose_layout(HAAR_STACK, CAM_ONLY, st)[1], "full", name)
            plan = {"shots": [{"from": 0, "to": 5, "layout": "cam"}, {"from": 5, "to": 20, "layout": "game"}]}
            self.assertEqual(styles.kit(name).shape(plan, 100, 120)["shots"],
                             [{"from": 0.0, "to": 20, "layout": "split", "zoom": 1.0}], name)

    def test_one_shot_for_the_whole_clip(self):
        plan = {"shots": [{"from": 0, "to": 5, "layout": "cam"}, {"from": 5, "to": 20, "layout": "game", "zoom": 1.4}]}
        self.assertEqual(ending.body_plan(plan, 100, 120)["shots"],
                         [{"from": 0.0, "to": 20, "layout": "split", "zoom": 1.0}])


if __name__ == "__main__":
    unittest.main()
