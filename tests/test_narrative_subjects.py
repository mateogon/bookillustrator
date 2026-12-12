import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from book_illustrator import auditoria_visual, contexto_escena, corte, produccion_imagen, seleccion
from tests.test_contexto_escena import corpus


class NarrativeInputTests(TestCase):
    def test_boolean_cannot_impersonate_first_visual_fact(self):
        fact = dict(index=True, status="correcto", observation="Visible.")
        self.assertFalse(auditoria_visual.context_pixels_pass([{}], {"facts": [fact]}))

    def test_preexisting_sol_pin_keeps_its_original_rules(self):
        ctx = dict(scene_context=True, scene_reanchor=True, scene_context_audit="calibrated")
        contract = [seleccion.draft_rules(ctx), seleccion.SCENE_DRAFT_SCHEMA, seleccion.R3_RULES,
                    seleccion.R3_REREAD, 3, seleccion.R3_MAX_OUTPUT_TOKENS]
        saved = dict(**ctx, profile=seleccion.R3_DRAFT, model=seleccion.R3_MODEL,
                     corpus_sha256="example", draft_contract_sha256=seleccion.digest(contract))
        with TemporaryDirectory() as tmp:
            self.assertEqual(seleccion.pin_drafter(Path(tmp), None, ctx, "example", {}, saved), saved)
        self.assertNotIn(contexto_escena.SUBJECT_RULES, seleccion.draft_rules(ctx))

    def test_wrappers_never_reach_the_drafter_detector_or_auditor(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "corpus.json"
            rows = corpus(["Fin secreto. " * 900, "Un gato saltó.", "Se tumbó.", "Fin secreto."])
            rows["paragraphs"][0]["eligible"] = False
            path.write_text(json.dumps(rows))
            ctx = seleccion.work_context(path)
            self.assertEqual(list(ctx["position"]), ["P0002", "P0003", "P0004"])
            self.assertEqual(ctx["scopes"], [("taller", 0, 3)])
            self.assertEqual(ctx["pages"], [1, 1, 1])
            self.assertEqual(ctx["boundaries"], [])
            self.assertEqual(seleccion.candidate_ids(ctx), set())
            self.assertEqual(ctx["snapshot"], path.read_bytes())
            ctx.update(prospective=True, draft_profile=seleccion.R3_DRAFT,
                       boundaries=corte.prefix_boundaries(ctx["paragraphs"]))
            card = dict(id="P0003", title="Gato", brief="Gato tendido.", contribution="", evidence=[])
            sources = [dict(id="c", value=1, block="b")]
            with patch.object(seleccion, "phase_call", return_value={"status": "offline", "fingerprint": "x"}) as calls:
                seleccion.prospective_detector(path.parent, None, ctx, "P0003")
                seleccion.draft_card(path.parent, None, ctx, "P0003", sources)
                seleccion.audit_card(path.parent, None, ctx, card, "audit")
            self.assertEqual(calls.call_count, 3)
            for call in calls.call_args_list:
                payload = json.dumps(call.args[3], ensure_ascii=False)
                self.assertIn("Un gato", payload)
                self.assertNotIn("secreto", payload)
                self.assertNotIn("P0001", payload)
            invalid = dict(id="P0001", quote="Fin secreto.")
            self.assertFalse(seleccion.citation_check([invalid], ctx, 0, 1, "core")[0])
            with self.assertRaises(ValueError):
                auditoria_visual.earlier_context(None, {**card, "scene_context": [{"evidence": [invalid]}]},
                                                 "Fin secreto.", path)

    def test_empty_segments_are_skipped_but_empty_books_are_rejected(self):
        data = corpus(["container", "first", "container", "second"])
        data["segments"] = [dict(id=str(i), start=p["id"], end=p["id"]) for i, p in enumerate(data["paragraphs"])]
        for p in data["paragraphs"]:
            p["eligible"] = p["text"] != "container"
        rows, segments = seleccion.narrative_view(data)
        self.assertEqual([s["id"] for s in segments], ["1", "3"])
        self.assertEqual([r["id"] for r in rows], ["P0002", "P0004"])
        for p in data["paragraphs"]:
            p["eligible"] = False
        with self.assertRaises(ValueError):
            seleccion.narrative_view(data)

    def test_new_subject_check_reuses_grouped_questions_and_survives_render(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "trial"
            root = folder / "contenido"
            root.mkdir(parents=True)
            path = folder / "corpus.json"
            path.write_text(json.dumps(corpus(["Un gato."])))
            ctx = seleccion.work_context(path)
            ctx.update(scene_context=True, scene_context_audit="calibrated", scene_reanchor=True)
            digest = seleccion.sha256(ctx["snapshot"]).hexdigest()
            pin = seleccion.pin_drafter(root, "fake", ctx, digest, {}, None)
            self.assertIn(contexto_escena.SUBJECT_RULES, seleccion.draft_rules(ctx))
            self.assertIn(contexto_escena.SUBJECT_RULES, seleccion.adapt_rules(ctx))
            result = dict(book="trial", reading_scope=seleccion.PROSPECTIVE_VERSION, corpus_sha256=digest,
                          draft_profile=pin, variants=[], scene_context_version=contexto_escena.VERSION,
                          scene_context_audit="calibrated")
            (root / "resultados.json").write_text(json.dumps(result))
            _, restored = produccion_imagen.selection_context(folder)
            card = dict(id="P0001", title="Animal", core={"text": "Un gato"}, brief="Un gato",
                        contribution="Escala", evidence=[], scene_context=[])
            with patch.object(seleccion, "phase_call", return_value={"status": "offline", "fingerprint": "x"}) as calls:
                for view in (ctx, restored, {**ctx, "subject_check": False}):
                    seleccion.audit_card(root, None, view, card, "audit")
            groups = [c.kwargs["questions"] for c in calls.call_args_list]
            self.assertEqual(len(groups), 3)
            self.assertEqual(groups[0], groups[1])
            self.assertEqual([q["name"] for q in groups[0]], [q["name"] for q in groups[2]])
            self.assertEqual(sum(q != old for q, old in zip(groups[0], groups[2])), 1)
            self.assertIn(contexto_escena.SUBJECT_AUDIT, groups[0][-1]["instructions"])
            self.assertNotIn(contexto_escena.SUBJECT_AUDIT, groups[2][-1]["instructions"])
