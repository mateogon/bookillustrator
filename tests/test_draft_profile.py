from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from book_illustrator import seleccion
from tests.test_contexto_escena import claim, corpus, raw_card, scores


class InterruptedSelection(Exception):
    pass


class DraftProfileTests(unittest.TestCase):
    def setUp(self):
        sandbox = TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name)

    def interrupt_at_discovery(self, *, slug="nueva", language="es", prepare=None, key="falso", output=None):
        output = output or self.root / "catalog"
        book = output / slug
        book.mkdir(parents=True, exist_ok=True)
        text = "La caja está cerrada. " + "En silencio. " * 150
        (book / "corpus.json").write_text(json.dumps(dict(corpus([text]), language=language)))
        root = book / "contenido"
        if prepare:
            prepare(root)
        with patch.object(seleccion, "discover", side_effect=InterruptedSelection) as discover:
            with self.assertRaises(InterruptedSelection):
                seleccion.run(slug, key, 1, output=output, content_mode=True, prospective=True)
        return root, discover.call_args.args[2]

    def test_pin_survives_interruption(self):
        root, ctx = self.interrupt_at_discovery()
        pin = seleccion.read_json(root / "perfil-redaccion.json")
        self.assertEqual(pin["profile"], seleccion.R3_DRAFT)
        self.assertEqual(ctx["draft_profile"], seleccion.R3_DRAFT)
        self.assertFalse((root / "resultados.json").exists())
        for key in (None, "falso"):
            _, resumed = self.interrupt_at_discovery(key=key)
            self.assertEqual(resumed["draft_profile"], pin["profile"])
        self.assertEqual(seleccion.read_json(root / "perfil-redaccion.json"), pin)

    def test_old_reservation_or_images_without_results_stay_luna(self):
        def prepare_reservation(root):
            path = root / "llamadas" / "legacy.json"
            path.parent.mkdir(parents=True)
            path.write_text('{"status":"unconfirmed"}')

        _, ctx = self.interrupt_at_discovery(prepare=prepare_reservation)
        self.assertEqual(ctx["draft_profile"], seleccion.LUNA_DRAFT)
        root, ctx = self.interrupt_at_discovery(slug="con-imagen", prepare=lambda root: (
            root.parent / "imagenes-finales").mkdir())
        self.assertEqual(ctx["draft_profile"], seleccion.LUNA_DRAFT)
        self.assertTrue((root / "perfil-redaccion.json").is_file())

    def test_lane_and_cache_only_do_not_promote(self):
        root, ctx = self.interrupt_at_discovery(key=None)
        self.assertEqual(ctx["draft_profile"], seleccion.LUNA_DRAFT)
        self.assertFalse((root / "perfil-redaccion.json").exists())
        root, ctx = self.interrupt_at_discovery(slug="control", language="en")
        self.assertEqual(ctx["draft_profile"], seleccion.LUNA_DRAFT)
        self.assertTrue(ctx["subject_check"])

    def test_pin_is_archived_and_non_first_phases_and_replay_keep_behavior(self):
        slug, output, pid = "nueva", self.root / "catalog", "P0001"
        root, _ = self.interrupt_at_discovery()

        def respond(key, model, rules, inputs, schema, **kwargs):
            if schema == seleccion.SCENE_DRAFT_SCHEMA:
                if model == seleccion.R3_MODEL:
                    self.assertEqual(kwargs["max_output_tokens"], 4096)
                    self.assertTrue(rules.endswith(seleccion.R3_RULES))
                else:
                    self.assertEqual(model, seleccion.WRITER)
                    self.assertNotIn("max_output_tokens", kwargs)
                    self.assertFalse(rules.endswith(seleccion.R3_RULES))
                return {"data": raw_card(pid)}
            self.assertEqual(model, seleccion.WRITER)
            self.assertNotIn("max_output_tokens", kwargs)
            return {"data": dict(motif="La caja", reason="Muestra el objeto", value=2,
                                 evidence=claim(pid, "La caja está cerrada.")["evidence"],
                                 omission={"text": "", "evidence": []})}

        def decide(key, model, inputs, questions, **kwargs):
            self.assertEqual(model, seleccion.WRITER)
            return {"answers": list(scores(questions, failed="contradiccion_material").values())}

        with patch.object(seleccion.api, "structured", side_effect=respond) as calls, patch.object(
                seleccion.api, "decisions", side_effect=decide):
            seleccion.run(slug, "falso", 1, output=output, content_mode=True, prospective=True)
            self.assertEqual([call.args[1] for call in calls.call_args_list],
                             [seleccion.WRITER, seleccion.R3_MODEL, seleccion.WRITER])
        result = root / "resultados.json"
        snapshot = result.read_bytes()
        archived = json.loads(snapshot)["draft_profile"]
        self.assertEqual(archived, seleccion.read_json(root / "perfil-redaccion.json"))
        (root / "perfil-redaccion.json").unlink()
        with patch.object(seleccion.api, "_post") as post:
            seleccion.run(slug, None, 1, output=output, content_mode=True, prospective=True)
            post.assert_not_called()
        self.assertEqual(result.read_bytes(), snapshot)

    def test_gap_keeps_luna_and_sol_cache_rates_match_trial(self):
        root, ctx = self.interrupt_at_discovery()
        pid = "P0001"
        rules = seleccion.draft_rules(ctx)
        inputs = seleccion.cut_input(ctx, pid, f"\n\nPárrafo de corte: {pid}.")
        sources = [{"id": "p", "block": "b", "value": 1}]
        with patch.object(seleccion, "phase_call", return_value={"fingerprint": "test", "status": "test"}) as call:
            seleccion.draft_card(root, "falso", ctx, pid, sources, phase="gap_draft")
            self.assertEqual(call.call_args.args[3], inputs)
            self.assertEqual(call.call_args.kwargs["rules"], rules)
            self.assertNotIn("model", call.call_args.kwargs)
            self.assertNotIn("max_output_tokens", call.call_args.kwargs)
        billed = {"model_requested": seleccion.R3_MODEL, "endpoint": "responses",
                  "usage": {"input_tokens": 4, "output_tokens": 1, "input_tokens_details": {
                      "cached_tokens": 1, "cache_write_tokens": 2, "cache_write_tokens_details": {"ttl_12h_tokens": 1}}}}
        self.assertEqual(seleccion.priced_text_attempt(billed), Decimal("0.0000196"))
