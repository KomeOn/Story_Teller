Before this, keep this planning I made with other ChatGPT:
# Story Teller — Suggestions and Decisions So Far

## 1. Product concept

1. Working name: Story Teller.
2. Product type: Desktop-first writing and narrative-planning application.
3. Target audience: Individual fiction and nonfiction writers initially, with potential expansion to publishers and other writing professionals.
4. Core purpose: Combine a prose-writing environment with a visual representation of a story's structure.
5. Key differentiator: A first-class diversion feature for developing parallel storylines while the main storyline continues independently.
6. Primary interface: A narrative graph that allows writers to see the overall story and explore deeper levels of detail.
7. Integrated writing: Users should be able to plan, navigate, and write within the same application.
8. Import and export: Support transferring manuscripts and project data to and from other writing tools where practical.
9. Cloud storage: Support is desirable, but should come after the initial local-first prototype.

## 2. Agreed product decisions

1. Desktop-first: Prioritize a desktop application rather than a web-first product.
2. Integrated editor: Include writing and narrative-planning tools in one application.
3. Initial users: Focus on individual writers.
4. Diversion behavior: Use a parallel arc; the main plot continues independently.
5. Diversion entry: Each diversion starts from a defined entry point in the main story.
6. Optional return: A diversion may reconnect to a later main-story scene, but reconnection is not mandatory.
7. Initial model complexity: Support one entry point and zero or one return point per diversion in the MVP.
8. Python-first development: Use Python as the primary language, reflecting the developer's strongest existing skill.

## 3. Narrative domain rules

1. Represent the story as a graph, not a strict tree.
2. Give every scene or narrative unit a stable, unique identity.
3. Keep each arc's scene ordering independent.
4. Ensure diversion operations never automatically alter the main sequence.
5. Separate narrative order from chronological order in the fictional world.
6. Treat character association separately from physical presence or absence.
7. Allow characters to appear across multiple arcs.
8. Maintain one source of truth for each scene's prose.
9. Use explicit, typed relationships between narrative elements.
10. Validate links and references when nodes are moved or deleted.
11. Never silently break relationships or discard content.
12. Keep domain rules independent of the desktop UI.

## 4. Suggested narrative entities

1. StoryProject: Project identity, metadata, and schema version.
2. StoryNode: A scene, beat, note, or other narrative unit.
3. StoryArc: The main arc or a parallel diversion arc.
4. Character: A reusable character record.
5. StoryEdge: A typed relationship between narrative elements.
6. Entry point: The main-story node associated with the start of a diversion.
7. Return point: An optional main-story node where a diversion reconnects.
8. Arc ordering: The sequence of scenes within a particular arc.

## 5. Suggested relationship types

1. `SEQUENCE` — one scene follows another within an arc.
2. `DIVERGES_TO` — links a main-story entry point to a diversion.
3. `RETURNS_TO` — links a diversion back to a main-story scene.
4. `REFERENCES` — connects related scenes without changing their sequence.

## 6. Graph and interface suggestions

1. Use a two-lane graph layout initially.
2. Display the main arc in one lane and diversions in separate lanes.
3. Use blue for the main arc and purple for diversion arcs.
4. Use a distinct visual style for return links.
5. Use solid lines for sequence edges and dashed lines for cross-references.
6. Make the selected node visually distinct.
7. Provide an outline view alongside the graph.
8. Provide an integrated prose editor.
9. Include a character-inspection panel.
10. Allow users to collapse or hide arcs to reduce visual clutter.
11. Use labels and line styles as well as colors to distinguish relationships.
12. Keep graph rendering separate from the underlying narrative data.

## 7. Essential graph interactions

1. Create a diversion from a selected main-story scene.
2. Add scenes to a selected diversion.
3. Set a diversion's return point.
4. Clear a return point without deleting the diversion.
5. Select a node from the graph or outline and open its associated prose document.
6. Reorder scenes within an arc without changing another arc.
7. Inspect a diversion's entry point, return point, scenes, and associated characters.
8. Handle deletion or movement of linked scenes explicitly.
9. Save and reopen projects without losing narrative relationships.
10. Keep the main sequence unchanged when working on diversions.

## 8. Suggested technical stack

1. Language: Python.
2. Desktop UI: PySide6 / Qt.
3. Graph rendering: Qt `QGraphicsScene` and `QGraphicsView`.
4. Initial prose editor: Qt `QTextEdit`, with possible later enhancement for more advanced writing features.
5. Persistence: SQLite using Python's built-in `sqlite3`.
6. Domain logic: Plain Python models and services, independent of the UI.
7. Manuscript export: `python-docx` for DOCX, with Markdown as another potential format.
8. Native project archive: JSON plus ZIP for preserving project structure and metadata.
9. Testing: `pytest`.
10. Packaging: PyInstaller or a comparable packaging tool, evaluated later.
11. Architecture: UI → application services → domain model → persistence and export services.
12. Commercial distribution consideration: Verify current PySide6/Qt licensing obligations before distributing a commercial product.

## 9. Suggested project structure

```
story_teller/
├── main.py
├── ui/
│   ├── main_window.py
│   ├── story_graph.py
│   ├── story_outline.py
│   ├── manuscript_editor.py
│   └── character_inspector.py
├── domain/
│   ├── models.py
│   ├── narrative_graph.py
│   └── diversion_service.py
├── services/
│   ├── project_service.py
│   └── export_service.py
├── storage/
│   ├── database.py
│   └── repositories.py
└── tests/
    ├── test_narrative_graph.py
    ├── test_diversions.py
    └── test_persistence.py
```

## 10. MVP scope

### Essential features

1. Create and save a story project.
2. Create and edit narrative nodes.
3. Create a main arc and parallel diversion arcs.
4. Set diversion entry and optional return points.
5. Add and reorder scenes within arcs.
6. View the story as a graph.
7. View the story as an outline.
8. Edit scene prose in the integrated editor.
9. Associate characters with scenes or arcs.
10. Persist projects locally in SQLite.
11. Export a manuscript.
12. Export and reimport the native project format.

### Features to defer

1. Cloud synchronization.
2. Real-time collaboration.
3. User accounts and online services.
4. AI-generated writing or plot suggestions.
5. Complex publishing workflows.
6. Advanced formatting and professional typesetting.
7. Alternative outcomes branching within diversions.
8. Advanced timeline visualization.
9. Highly customized graph layouts and animations.
10. Extensive integrations with third-party writing applications.

## 11. Import, export, and storage suggestions

1. Create a versioned native project format that preserves narrative structure and metadata.
2. Support DOCX manuscript export.
3. Consider Markdown import/export.
4. Consider JSON or GraphML for structural interchange.
5. Consider PDF or SVG export for visual diagrams.
6. Keep manuscript export separate from project-archive export.
7. Do not assume a universal format can preserve every feature across all writing applications.
8. Defer cloud synchronization until local persistence and project integrity are reliable.

## 12. Testing and validation suggestions

1. Test that creating a diversion does not alter the main sequence.
2. Test that reordering diversion scenes affects only the diversion.
3. Test valid and invalid return points.
4. Test clearing a return point while preserving content.
5. Test project save/reload integrity.
6. Test deletion and movement of linked nodes.
7. Test character associations across arcs.
8. Test that editing a scene updates the same document wherever it is accessed.
9. Have five writers test the diversion workflow.
10. Use an initial usability target of at least four out of five testers completing the core workflow without assistance.
11. Treat usability results as prototype evidence, not proof of market demand.

## 13. Existing alternatives to investigate

These tools were identified as relevant comparisons during the initial discussion:

1. Scrivener — manuscript-focused writing and organization.
2. Plottr — visual plotting, plotlines, and planning.
3. Twine — branching and interactive narrative.
4. Obsidian Canvas — visual organization of linked notes.

The recommendation was to investigate whether Story Teller's integrated writing and parallel-diversion workflow solves a meaningful unmet need before committing to a large build.

## 14. Feasibility and risks

1. Technical feasibility: High; the core model and desktop application are achievable with established technologies.
2. Commercial feasibility: Uncertain until writer needs and willingness to adopt the workflow are validated.
3. Main UX risk: Graphs may become cluttered in complex stories.
4. Main domain risk: Confusing narrative sequence, chronology, character presence, and arc relationships.
5. Main compatibility risk: Third-party import/export formats may not preserve all structure.
6. Main development risk: Building a polished graph and long-form writing editor may take more effort than expected.
7. Main strategic risk: Existing writing tools already cover parts of the proposed functionality.
8. Recommendation: Proceed with conditions—validate the diversion workflow early and build a small prototype before expanding scope.

## 15. Initial development roadmap

| Phase                   | Main tasks                                                      | Estimated effort |
| ----------------------- | --------------------------------------------------------------- | ---------------- |
| 1. Domain model         | Define entities, rules, and diversion services; write tests     | 2–4 days         |
| 2. Persistence          | Implement SQLite and sample project                             | 2–3 days         |
| 3. Graph and outline    | Render arcs, nodes, edges, and selection                        | 4–8 days         |
| 4. Integrated editor    | Connect scene selection to prose editing and diversion controls | 3–6 days         |
| 5. Export and usability | Add exports, validate round-tripping, test with writers         | 3–5 days         |

The estimates are approximate and may overlap. The overall initial prototype estimate is around 3–6 weeks for one developer, depending on UI complexity and available time.

## 16. Current next actions

The domain model, diversion services, SQLite persistence, sample project,
PySide6 interface, integrated editor, exports, and native project archive are
implemented. The current release-readiness work is:

1. Conduct five writer sessions using
   `docs/usability/milestone-5-test-plan.md` and record actual results in
   `docs/usability/milestone-5-findings.md`.
2. Prioritize and implement usability changes based on observed issues, then
   repeat the relevant parts of the workflow to confirm the fixes.
3. Review the portable Windows build and user-facing setup instructions as
   part of preparing a usable prototype handoff.
4. Revisit scope decisions only after usability evidence is available; do not
   treat the usability target as proof of market demand.

## 17. Outstanding decisions

1. **Development platform:** The current prototype and portable packaging target Windows.
   Linux and macOS builds have not been established.
2. **Branching inside diversions:** The MVP keeps diversions linear; alternative
   outcomes remain deferred.
3. **Editor sophistication:** The current editor is a plain-text MVP with
   structured dialogue and action directions. Writer feedback should guide any
   long-form writing enhancements.
4. **Third-party import:** No manuscript import workflow is implemented.
   Decide which formats matter after observing the target writers' workflows.
5. **Cloud and collaboration:** Cloud sync, accounts, and real-time
   collaboration remain deferred; first establish the needs that would justify
   them.
6. **Commercial validation:** Usability sessions evaluate whether people can
   use the prototype. Separate interviews and willingness-to-adopt research
   would be needed before making a commercial decision.

The domain, persistence, graph/outline, integrated editor, export, archive, and
Windows packaging work is implemented. Milestone 5 remains open for the real
writer sessions and resulting follow-up work.

## 18. Milestone 3 acceptance criteria — Graph and outline

Milestone 3 is complete when the graph and outline meet all of the following criteria using a `StoryProject` as their source of truth:

1. **Arc membership is visible:** Every scene ID listed in an arc's `scene_ids_in_order` appears exactly once in that arc's graph lane and outline group. A scene's title is display text only; identity and selection use its stable scene ID.
2. **Unassigned scenes are not hidden:** Every project scene not assigned to an arc appears in an explicit “Unassigned scenes” outline group and an explicit unassigned area or lane in the graph. A scene assigned to multiple arcs is represented in each relevant arc while still resolving selection to the same scene ID and prose.
3. **Arc order is preserved independently:** Within each arc, nodes appear in the order of `scene_ids_in_order`. Rendering or changing one diversion's order does not reorder or otherwise modify the main arc or another diversion.
4. **Relationships are distinguishable:** Consecutive scenes in an arc are connected as sequence relationships. Each diversion entry is drawn from its configured main-arc entry scene to the first scene in that diversion. A configured return is drawn from the diversion's last scene to its configured main-arc return scene; when no return is configured, no return edge is drawn. Reference edges are visually distinct from both sequence and diversion links. Labels or line styles supplement color so relationship types remain identifiable without color alone.
5. **Selection stays synchronized by ID:** Selecting a scene node in the graph selects the matching outline item and opens that same scene in the editor. Selecting a scene in the outline highlights the matching graph node and opens it in the editor. This works for duplicate scene titles and does not create a repeated-selection loop.
6. **Empty or incomplete projects remain understandable:** An empty project displays a clear empty state in both graph and outline without raising an exception. Empty arcs remain identifiable but contain no scene nodes. Unassigned scenes remain accessible as specified above; missing or invalid scene references do not cause unrelated scenes to disappear silently.

These criteria define graph and outline rendering, navigation, and selection only. Creating or editing arcs, scenes, diversion links, and their ordering through UI controls remains outside this milestone unless added to its scope explicitly.

## 19. Milestone 4 — Integrated editor ✅ Complete

- [x] A single application window coordinates the outline, prose editor, graph, and active project.
- [x] Scene prose and titles edit the canonical `StoryProject` by stable scene ID and save through the SQLite project service.
- [x] Scene dialogue can be added, edited, and removed as structured speaker/text rows; project characters are available as speaker choices.
- [x] A read-only, screenplay-style view displays only the selected scene, with action directions and speaker lines in order.
- [x] The editor reports in-memory, saved, and failed-save states; unsaved in-memory work is offered for saving before opening or closing.
- [x] The MVP editor uses plain text, so visible formatting controls do not promise formatting that storage cannot preserve.
- [x] Writers can create scenes, create diversions from main-story scenes, add scenes to arcs, set or clear optional return points, and move scenes within an arc.
- [x] Graph and outline refresh after edits while keeping scene selection synchronized; diversion operations preserve independent arc ordering through the domain service.
- [x] Editing-service and UI integration tests cover project persistence, editing, scene creation, and cross-pane synchronization.

Verification: `story_board/Scripts/python.exe -m pytest -q` — 67 tests passed.

## 20. Milestone 5 — Export and usability

### Acceptance criteria

1. DOCX and Markdown manuscript exports include the project title and description,
   preserve project arc order and each arc's independent scene order, include
   dialogue and prose, and include unassigned scenes in a clear section.
2. Manuscript exports keep arcs in separate sections and do not imply that
   parallel arcs share a chronological order.
3. Native `.storyzip` export and import preserve all project IDs, metadata,
   prose, characters, tags, arcs and their order, diversion links, and typed
   scene edges.
4. The native archive uses a versioned JSON manifest. Unsupported versions,
   malformed archives, unsafe archive paths, and invalid narrative references
   are rejected with useful errors; import does not mutate an active project
   until validation succeeds.
5. The File menu exposes manuscript DOCX/Markdown export and native project
   archive import/export. Archive import asks before replacing the active
   project and leaves the imported project in memory until it is saved as a
   `.storydb` working copy.
6. Automated tests cover content/order, full project round-tripping, malformed
   and unsupported archives, invalid references, and UI actions.
7. Five writers complete the usability task script, with a target of at least
   four completing the core workflow without assistance. Results and follow-up
   issues are recorded. This is prototype usability evidence, not market proof.
8. User documentation explains manuscript contents, archive behavior, and
   current limitations.
9. The selected-scene reader shows only that scene. It labels the outline
   summary separately from opening action, then displays speaker lines and
   blank-speaker action directions in their authored order.
10. The editor lets writers update the short scene description independently
    of prose and provides a direct **Add action direction** control.

### Task status

- [x] DOCX manuscript exporter.
- [x] Markdown manuscript exporter.
- [x] Versioned native ZIP/JSON project archive import and export.
- [x] File menu integration with safe validation and project replacement flow.
- [x] Export, archive, and UI automated tests.
- [x] User documentation and writer usability session materials.
- [x] Scene editor supports structured dialogue rows with character speaker choices and manuscript export.
- [x] Selected-scene script reader separates the scene summary from ordered dialogue and action directions.
- [x] Scene descriptions can be edited independently, and action directions have a dedicated insert control.
- [ ] Conduct five writer sessions and record the actual results in
  `docs/usability/milestone-5-findings.md`.

The implementation and automated validation tasks are complete. The milestone
remains open until real writer sessions are conducted; no participant findings
are claimed in advance.
