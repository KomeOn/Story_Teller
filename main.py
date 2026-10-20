"""Launch the Story Teller prototype."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QSplitter

from ui.scene_editor import SceneEditorPane
from ui.scene_list import SceneListPane
from ui.story_graph import StoryGraphPane


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Story Teller")

    window = QSplitter(Qt.Orientation.Horizontal)
    scene_list = SceneListPane()
    scene_editor = SceneEditorPane()
    story_graph = StoryGraphPane()
    scene_list.scene_selected.connect(scene_editor.load_scene)
    scene_list.scene_selected.connect(story_graph.focus_scene)
    story_graph.scene_selected.connect(scene_list.select_scene)
    window.addWidget(scene_list)
    window.addWidget(scene_editor)
    window.addWidget(story_graph)
    window.setStretchFactor(0, 0)
    window.setStretchFactor(1, 1)
    window.setStretchFactor(2, 1)
    window.setSizes([300, 620, 480])
    window.setWindowTitle("Story Teller")
    window.resize(1440, 780)
    window.show()
    scene_editor.load_scene(scene_list.tree.currentItem().text(0))
    story_graph.focus_scene(scene_list.tree.currentItem().text(0))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
