# From EPUB to illustration

Book Illustrator looks for scenes where an image helps the reader make sense of a place, an action, or a relationship. For each scene, a brief specifies **who does what, where, and when**. The image should preserve what the reader has yet to discover.

![Book Illustrator pipeline from eligible prose through cited scene facts, Decisions review, rendering and visual checks to EPUB export. A separate local lookup stops at a character offset.](pipeline.svg)

[Editable diagram source](pipeline.dot)

## Current CLI

1. **Prepare.** Keep paragraph IDs and XHTML anchors. Exclude structural containers from model input before computing context windows. A wrapper can duplicate the ending of a chapter ahead of its first paragraph.
2. **Detect and draft.** Luna proposes candidates at fixed paragraph ends. The writer sees a reading prefix bounded by five earlier cache segments. On fresh Spanish runs Sol rereads up to three paragraphs at the cut. English drafts use Luna. New runs pin the writer, corpus hash and instruction contract in `contenido/perfil-redaccion.json`. Keep older output directories intact to replay their original receipts. Use a separate clean checkout for a fresh selection of that edition.
3. **Cite.** The writer distinguishes actor, observer, age at the depicted moment, species, physical traits and framing. It may supply up to eight scene facts with one to three literal citations each. A distinctive misplaced quote can be reassigned to a unique match within the allowed window. Both IDs remain in the record.
4. **Check.** Decisions receives the exact proposed image prompt, evidence and reading prefix. It evaluates seven questions together. When a material fact might be earlier, the repair may extend the window backwards by five segments. It cannot move the cutoff. A rewritten prompt needs a new decision.
5. **Render and verify.** The renderer checks the prompt hash and replays the decision locally. Image review combines a blind inventory, an editorial review and a comparison of any cited scene facts against the color and e-ink images. Later prose is available only as a spoiler check in editorial review. The renderer never receives it. An approved image needs matching review receipts at export.

## Reading position and character continuity

[LORE's visibility rule](https://github.com/Jatin-Roopchandani/LORE/blob/f4dff491e0cbeb01a56f4d0a8139797d3c8d8e12/lore/query/visible.py) limits retrieval by book and chapter. Its [identity queries](https://github.com/Jatin-Roopchandani/LORE/blob/f4dff491e0cbeb01a56f4d0a8139797d3c8d8e12/lore/query/identity.py) restrict aliases and relationships to evidence the reader has reached. These are design references. This project has no LORE dependency.

The offline `recall` command truncates the current paragraph **before matching**. It returns only matching IDs and visible prose. It excludes headings, scene summaries and illustration titles. Invalid positions fail without returning a partial result. The caller supplies the reading position. A browser or device must map its own location to the normalized text before using this command.

A passage can identify the right speaker while leaving a previously established beard unspecified. A second illustration can also change hair even when the prompt describes the correct gesture. The current audit checks one scene at a time. It can miss a fact absent from the brief and does not compare faces across images.

A future continuity experiment should keep a separate record for each cited fact, alias and relationship. Track **when the reader learned it** separately from **when it applies in the story**. Retrieve only facts known at the cutoff and applicable to the depicted moment. Test a later alias, a changed appearance and a childhood memory against the same cuts, with and without the previous approved image. Treat a generated image as a visual reference only. The text remains authoritative.

## Targeted evaluation

Of 20 previously difficult passages across five works, 13 briefs passed immediately, two passed after repair and five were withheld. Of four directly approved prompts rendered for one work with the intended subject, two images needed further edits. These cases were selected for known problems. They do not estimate a general image error rate.

## Separate three-pass lab experiment

The following R15 experiment tested prompts. Its three passes are separate from the CLI described above.

Each pass receives the **last 32 eligible paragraphs** and can look up any earlier eligible paragraph by ID. Citations let the next pass check who was present, who performed a gesture, and how old a person was in a memory. A previous detail carries forward when the prose supports its use in the current scene.

| Pass | What it produces |
| --- | --- |
| **Cast reader** | Identifies the moment and who is physically present. Distinguishes who acts, who is acted on, and who observes. Checks the stage of life and cites the relevant prose. |
| **Composer** | Works from the cast and the source. Gives each relevant figure a distinct visual cue, such as a gesture, a position, or a relationship with an object. Records evidence for an exclusion. |
| **Editor** | Checks the exact prompt against the cast and source. Verifies who does what, where, and when. Keeps a sound prompt byte for byte or applies a targeted correction with citations. |

The renderer combines the visual directions with the book's style. Paragraph IDs and citations stay in the review record. In the CLI pipeline, Decisions evaluates the brief before sequence selection. After generation, visual review compares the image with the passage before exporting the color and grayscale BOOX editions.

A nearby later paragraph can clarify a useful detail if it belongs to the same moment and preserves what the reader still has to discover. A separate experiment tested this editorial rule. The R15 confirmation used prose through the cutoff.

### R15 evaluation

- **Held-out evaluation.** The full method passed 27 of 28 returning-character pairs across eight works. All 28 focal briefs were faithful to the passage, and two blind AI reviews found no spoilers across 56 prompts. In the remaining pair, the second composition left the returning character out of frame.
- **Paired development test.** On the same 28 pairs, adding the editor raised the result from 24 to 25 passes. The editor recovered one material omission and retained the previous 24 passes.
- **Appearance history.** A separate matched comparison passed 21/28 with a record of previous illustrations and 22/28 without one. Both variants could consult earlier prose. The three-pass method can use a character's earlier description even if that character has never been illustrated.
- **Actor attribution.** Two additional blind tests caught the same type of briefing ambiguity that had allowed an image to assign a visible trait or action to the observer. The new prompts clearly assigned the trait or action to the right person. Those tests stopped at the prompt.

## Estimate processing costs

Narrative words drive the text estimate. The number of planned illustrations drives generation and visual review. At the earlier production rates, a 7,500-word chapter with five illustrations costs about **USD 0.20** and a 75,000-word book with 50 costs **USD 1.98**. [Per-stage rates and density examples](COSTS.md)

To regenerate the diagram, run this command from the repository root with Graphviz installed.

```sh
dot -Tsvg docs/pipeline.dot -o docs/pipeline.svg
```
