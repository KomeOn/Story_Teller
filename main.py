"""Launch the Story Teller prototype."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QSplitter

from samples.sample_project import create_sample_project
from ui.scene_editor import SceneEditorPane
from ui.scene_list import SceneListPane
from ui.story_graph import StoryGraphPane


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Story Teller")

    project = create_sample_project()
    window = QSplitter(Qt.Orientation.Horizontal)
    scene_list = SceneListPane(project)
    scene_editor = SceneEditorPane(project)
    story_graph = StoryGraphPane(project)
    scene_list.scene_selected.connect(scene_editor.load_scene)
    scene_list.scene_selected.connect(story_graph.focus_scene)
    story_graph.scene_selected.connect(scene_list.select_scene)
    story_graph.scene_selected.connect(scene_editor.load_scene)
    window.addWidget(scene_list)
    window.addWidget(scene_editor)
    window.addWidget(story_graph)
    window.setStretchFactor(0, 0)
    window.setStretchFactor(1, 1)
    window.setStretchFactor(2, 1)
    window.setSizes([300, 620, 480])
    window.setWindowTitle(f"Story Teller — {project.project_name}")
    window.resize(1440, 780)
    window.show()
    selected_scene_id = scene_list.tree.currentItem().data(0, Qt.ItemDataRole.UserRole)
    scene_editor.load_scene(selected_scene_id)
    story_graph.focus_scene(selected_scene_id)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
