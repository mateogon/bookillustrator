from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from book_illustrator import contexto_escena, seleccion


def corpus(texts):
    rows = [dict(id=f"P{i:04d}", text=text, page=i, chapter="Taller") for i, text in enumerate(texts, 1)]
    return dict(paragraphs=rows, segments=[dict(id="taller", start=rows[0]["id"], end=rows[-1]["id"])])


def claim(pid, quote, text=None, **fields):
    return {"text": text or quote, "evidence": [{"id": pid, "quote": quote}], **fields}


def raw_card(pid, *facts):
    return dict(omit=False, title="La caja", core=claim(pid, "La caja está cerrada."),
                contribution="Permite imaginar la caja", accessories=[], scene_context=list(facts),
                context_needs_earlier=False, omission={"text": "", "evidence": []})


def scores(questions, *, failed=None):
    low = {"revela", "riesgo_contenido", "contradiccion_material", "adicion_material", "omision_material"}
    result = {q["name"]: {"name": q["name"], "type": "predicate", "probability": 0.10 if q["name"] in low else 0.90}
              for q in questions}
    if failed:
        result[failed]["probability"] = 1 - result[failed]["probability"]
    return result


class SceneContextTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pid = "P0002"
        self.ctx = self.context(["Una caja de latón.", "La caja está cerrada.", "Luego se supo que había cuadernos."])

    def context(self, texts):
        path = self.root / "corpus.json"
        path.write_text(json.dumps(corpus(texts)))
        return {**seleccion.work_context(path), "prospective": True, "scene_context": True,
                "scene_prompt_renderer": contexto_escena.scene_prompt}

    def test_context_validates_literal_citations_and_ends_at_cut(self):
        valid = claim("P0001", "de latón", "La caja es de latón", kind="utileria")
        card = seleccion.make_card(raw_card(self.pid, valid), self.ctx, self.pid)
        self.assertEqual(card["draft_status"], "utilizable")
        self.assertEqual([c["id"] for c in card["evidence"]], [self.pid, "P0001"])
        self.assertIn("La caja es de latón", contexto_escena.scene_prompt(card))
        self.assertNotIn("P0001", contexto_escena.scene_prompt(card))
        for invalid in [claim("P0003", "había cuadernos", kind="utileria"),
                        claim("P0001", "de plata", kind="utileria"), {"kind": "encuadre", "text": "fuera"}]:
            with self.subTest(invalid=invalid):
                result = seleccion.make_card(raw_card(self.pid, valid, invalid), self.ctx, self.pid)
                self.assertEqual(result["draft_status"], "contexto_sin_soporte_literal")
                self.assertIsNone(result["brief"])

    def test_reanchors_one_distinctive_literal_citation_with_provenance(self):
        quote = "Una linterna triangular ennegrecida quedó sobre el alféizar."
        ctx = self.context([quote, "Todavía estaba en la habitación.", "La caja está cerrada."])
        raw = raw_card("P0003", claim("P0002", quote, "La linterna es triangular", kind="utileria"))
        card = seleccion.make_card(raw, ctx, "P0003")
        self.assertEqual(card["draft_status"], "utilizable")
        original = {"id": "P0001", "reported_id": "P0002", "quote": quote, "part": "scene_context_1"}
        self.assertEqual(card["scene_context"][0]["evidence"], [original])
        self.assertIn(original, card["evidence"])
        facts, errors = contexto_escena.validate(card["scene_context"], ctx["paragraphs"], ctx["position"], 0, 2)
        self.assertEqual(facts, card["scene_context"])
        self.assertEqual(errors, [])
        old = seleccion.make_card(raw, {**ctx, "scene_reanchor": False}, "P0003")
        self.assertEqual(old["draft_status"], "contexto_sin_soporte_literal")

    def test_citation_reanchor_rejects_ambiguous_short_paraphrased_and_outside_scope(self):
        distinct = "Una linterna triangular ennegrecida quedó sobre el alféizar."
        other = "El velador guardó seis cubiertos largos bajo el mantel."
        ctx = self.context([distinct, "La caja está cerrada.", distinct, other])
        cases = [
            (0, 2, "P0002", distinct),  # Two exact matches within scope.
            (0, 1, "P0003", distinct),  # Reported paragraph is future at this cut.
            (0, 1, "P0002", other),  # Exact literal exists only after the cut.
            (1, 2, "P0001", distinct),  # Reported paragraph precedes the available prefix.
            (1, 1, "P0002", distinct),  # Literal appears only before the available prefix or after the cut.
            (0, 1, "P0002", "sobre el alféizar"),
            (0, 1, "P0002", "Una linterna ennegrecida quedó sobre el alféizar."),
            (0, 1, "P9000", distinct),
        ]
        for lower, upper, pid, quote in cases:
            with self.subTest(lower=lower, upper=upper, pid=pid, quote=quote):
                facts, errors = contexto_escena.validate([claim(pid, quote, kind="utileria")], ctx["paragraphs"],
                                                         ctx["position"], lower, upper)
                self.assertFalse(facts)
                self.assertTrue(errors)

    def test_focused_repair_extends_only_backwards_and_persists_exact_prompt(self):
        self.pid = "P0010"
        self.ctx = self.context(["Una caja de latón."] + ["En la habitación."] * 8 +
                                ["La caja está cerrada.", "Luego encontraron los cuadernos."])
        self.ctx["boundaries"] = list(range(1, 12))
        omitted = raw_card(self.pid)
        omitted.update(omit=True, context_needs_earlier=True,
                       omission=claim(self.pid, "La caja está cerrada.", "Falta el material original de esta caja"))
        repaired = raw_card(self.pid, claim("P0001", "de latón", "La caja es de latón", kind="utileria"))
        seen = []

        def phase_call(root, key, phase, inputs, *, schema=None, questions=None, **kwargs):
            seen.append((phase, json.dumps(inputs, ensure_ascii=False)))
            if schema:
                self.assertEqual(schema, seleccion.SCENE_DRAFT_SCHEMA)
            data = {"draft": omitted, "scene_repair": repaired}.get(phase)
            return {"status": "completed", "fingerprint": phase, "data": data or scores(questions)}

        sources = [{"block": "b", "id": "motivo", "value": 2}]
        with patch.object(seleccion, "phase_call", side_effect=phase_call):
            card, _ = seleccion.draft_card(self.root, None, self.ctx, self.pid, sources)
            self.assertEqual(card["draft_status"], "contexto_material_pendiente")
            self.assertEqual(len(seleccion.repair_scene(self.root, None, self.ctx, card)), 2)
            self.assertEqual(seleccion.repair_scene(self.root, None, self.ctx, card), [])
        [pick] = seleccion.variant_pool([card], "contenido")
        self.assertTrue(pick["scene_context_extended"])
        self.assertEqual(pick["draft_call"], "scene_repair")
        self.assertEqual(pick["prompt_sha256"], sha256(contexto_escena.scene_prompt(pick).encode()).hexdigest())
        draft, repair, audit = [payload for _, payload in seen]
        self.assertNotIn("P0001", draft)
        self.assertIn("Una caja de latón.", repair)
        self.assertIn("Una caja de latón.", audit)
        self.assertIn("Datos visibles", audit)
        self.assertTrue(all("cuadernos" not in payload for _, payload in seen))

    def test_approved_reillustration_starts_from_the_cited_core_only(self):
        prior = dict(id=self.pid, status="aprobada", core=claim(self.pid, "La caja está cerrada."),
                     title="Los cuadernos", extra="Luego se supo que había cuadernos.")
        sources = [{"block": "b", "id": "motivo", "value": 2}]
        receipt = {"status": "completed", "data": raw_card(self.pid), "fingerprint": "local"}
        with patch.object(seleccion, "phase_call", return_value=receipt) as api:
            seleccion.draft_card(self.root, None, self.ctx, self.pid, sources, prior_pick=prior)
            material = json.dumps(api.call_args.args[-1], ensure_ascii=False)
            self.assertIn("Motivo anterior aprobado para retocar", material)
            self.assertNotIn("cuadernos", material)
            prior["core"]["evidence"] = [{"id": "P0003", "quote": "había cuadernos"}]
            with self.assertRaises(ValueError):
                seleccion.draft_card(self.root, None, self.ctx, self.pid, sources, prior_pick=prior)
            self.assertEqual(api.call_count, 1)

    def test_calibrated_predicates_measure_material_error_and_survive_pick_replay(self):
        ctx = {**self.ctx, "scene_context_audit": "calibrated"}
        (self.root / "llamadas").mkdir()
        sources = [{"block": "b", "id": "motivo", "value": 2}]
        with patch.object(seleccion, "phase_call", return_value={
            "status": "completed", "data": raw_card(self.pid), "fingerprint": "draft",
        }):
            card, _ = seleccion.draft_card(self.root, None, ctx, self.pid, sources)

        def decision(key, model, inputs, questions, **kwargs):
            risk_names = {"contradiccion_material", "adicion_material", "omision_material"}
            self.assertTrue(risk_names.issubset(q["name"] for q in questions))
            self.assertNotIn("fidelidad_contexto", {q["name"] for q in questions})
            answers = scores(questions)
            for name in risk_names:
                answers[name]["probability"] = 0.30
            return {"answers": list(answers.values())}

        with patch.object(seleccion.api, "decisions", side_effect=decision) as api:
            approval, receipt = seleccion.audit_card(self.root, "fake", ctx, card, "audit")
            self.assertTrue(approval["eligible"])
            pick = seleccion.describe_pick(card, card, approval, "original")
            self.assertEqual(pick["scene_context_audit"], "calibrated")
            replayed, cached = seleccion.audit_card(self.root, None, self.ctx, pick, "audit")
            self.assertEqual(replayed, approval)
            self.assertEqual(cached, receipt)
            api.assert_called_once()

    def test_migrated_root_reuses_only_identical_detector_receipts(self):
        previous = self.root / "seleccion/demo/contenido"
        migrated = self.root / "seleccion-contexto-v1/demo/contenido"
        (previous / "llamadas").mkdir(parents=True)
        migrated.mkdir(parents=True)
        inputs = seleccion.prospective_detection_input(self.ctx, self.pid)
        options = {"schema": seleccion.PROSPECTIVE_DETECT_SCHEMA, "anonymous": True,
                   "rules": seleccion.PRODUCTION_DETECT_RULES}
        with patch.object(seleccion.api, "structured", return_value={"data": {}}) as api:
            original = seleccion.phase_call(previous, "fake", "detect", inputs, **options)
            replayed = seleccion.phase_call(migrated, None, "detect", inputs, **options)
            self.assertEqual(replayed, {**original, "cache_source": "previous_prospective_selection"})
            self.assertFalse((migrated / "llamadas").exists())
            with self.assertRaises(RuntimeError):
                seleccion.phase_call(migrated, None, "detect", inputs, **{**options, "model": "different-model"})
            target = previous / "llamadas" / (original["fingerprint"] + ".json")
            target.write_text(json.dumps({**original, "protocol_sha256": "invalid"}))
            with self.assertRaises(RuntimeError):
                seleccion.phase_call(migrated, None, "detect", inputs, **options)
            api.assert_called_once()

    def test_normal_run_discards_prompt_rejected_after_repair_and_replays_receipts(self):
        slug = "private-test"
        book = self.root / slug
        book.mkdir()
        (book / "corpus.json").write_text(json.dumps(corpus(["La caja está cerrada. " + "En silencio. " * 150])))
        pid = "P0001"

        def response(key, model, rules, inputs, schema, **kwargs):
            if schema == seleccion.SCENE_DRAFT_SCHEMA:
                return {"data": raw_card(pid)}
            self.assertEqual(schema, seleccion.PROSPECTIVE_DETECT_SCHEMA)
            return {"data": dict(motif="La caja", reason="Muestra el objeto", value=2,
                                 evidence=claim(pid, "La caja está cerrada.")["evidence"],
                                 omission={"text": "", "evidence": []})}

        def decisions(key, model, inputs, questions, **kwargs):
            self.assertIn("contradiccion_material", [q["name"] for q in questions])
            self.assertIn("Motivo principal", json.dumps(inputs))
            return {"answers": list(scores(questions, failed="contradiccion_material").values())}

        with patch.object(seleccion.api, "structured", side_effect=response) as responses, patch.object(
                seleccion.api, "decisions", side_effect=decisions) as audits:
            seleccion.run(slug, "fake", 1, content_mode=True, output=self.root, prospective=True)
        self.assertEqual(responses.call_count, 3)  # Detector, draft, one focused repair.
        self.assertEqual(audits.call_count, 2)
        result_path = book / "contenido/resultados.json"
        snapshot = result_path.read_bytes()
        result = json.loads(snapshot)
        self.assertEqual(result["scene_context_version"], contexto_escena.VERSION)
        self.assertEqual(result["scene_context_audit"], "calibrated")
        self.assertEqual(result["cards"][0]["final_status"], "abstencion_por_contexto")
        self.assertEqual(result["variants"][0]["picks"], [])
        with patch.object(seleccion.api, "structured") as responses, patch.object(seleccion.api, "decisions") as audits:
            seleccion.run(slug, None, 1, content_mode=True, output=self.root, prospective=True)
            responses.assert_not_called()
            audits.assert_not_called()
        self.assertEqual(result_path.read_bytes(), snapshot)
