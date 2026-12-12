import base64
import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile

from PIL import Image

from book_illustrator import auditoria_visual, contexto_escena, muestras, produccion_imagen, seleccion
from book_illustrator.coleccion import atomic_write, encode
from book_illustrator.imagenes import IMAGE_OPTIONS, png_sha256
from book_illustrator.render_prompt import production_prompt, require_audited_prompt


def answers(questions):
    return [{"name": question["name"], "type": "predicate", "probability":
             0.9 if question["name"] in {"visible", "aporte", "fidelidad_contexto", "prompt_representable"} else 0.1}
            for question in questions]


def vision_client(*replies):
    client = Mock()
    responses = []
    for reply in replies:
        answer = Mock(_request_id="mock-vision", status="completed", model=auditoria_visual.MODEL,
                      output_text=json.dumps(reply))
        answer.usage.model_dump.return_value = {"input_tokens": 100, "output_tokens": 10}
        responses.append(answer)
    client.responses.create.side_effect = responses
    return client


class SceneRenderTest(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.slug = "taller"
        self.book = self.root / self.slug
        self.source = self.root / "source.epub"
        with ZipFile(self.source, "w") as epub:
            epub.writestr("scene.xhtml", '<html xmlns="http://www.w3.org/1999/xhtml"><body>'
                          '<p>A brass box.</p><p>A map appears.</p></body></html>')
        self.source_hash = sha256(self.source.read_bytes()).hexdigest()
        self.fact = {"kind": "utileria", "text": "A box made of brass",
                     "evidence": [{"id": "P0001", "quote": "A brass box", "part": "scene_context_1"}]}
        self.pick = {"id": "P0001", "title": "The hidden map", "core": {"text": "A box"}, "brief": "A box",
                     "scene_context": [self.fact], "scene_context_version": contexto_escena.VERSION}

    def test_render_ignores_metadata_and_evidence_and_detects_a_prompt_change(self):
        prompt = production_prompt(self.slug, None, self.pick)
        self.assertIn(self.fact["text"], prompt)
        for private in (self.pick["title"], self.fact["evidence"][0]["quote"], self.pick["id"], self.slug):
            self.assertNotIn(private, prompt)
        sealed = {**self.pick, "prompt_sha256": sha256(prompt.encode()).hexdigest()}
        require_audited_prompt(sealed, prompt)
        with self.assertRaises(ValueError):
            require_audited_prompt(sealed, prompt.replace("brass", "steel"))
        legacy = {k: v for k, v in self.pick.items() if k not in {"scene_context", "scene_context_version"}}
        self.assertNotIn(self.fact["text"], production_prompt(self.slug, None, legacy))

    def test_independent_pixel_check_records_and_replays_an_ambiguity(self):
        png = self.root / "image.png"
        Image.new("RGB", (1200, 800), "orange").save(png)
        decision = {"facts": [{"index": 1, "status": "ambiguo", "observation": "Material indeterminado."}]}
        client = vision_client(decision)
        for _ in range(2):
            self.assertEqual(auditoria_visual.review_context_pixels(client, self.root, png, [self.fact]),
                             (decision, "withheld"))
        client.responses.create.assert_called_once()
        inputs = client.responses.create.call_args.kwargs["input"][0]["content"]
        self.assertEqual([item["type"] for item in inputs], ["input_text", "input_image", "input_image"])
        self.assertEqual(json.loads(inputs[0]["text"]), [{"index": 1, "kind": "utileria", "text": self.fact["text"]}])
        for item, mode in zip(inputs[1:], ("RGB", "L"), strict=True):
            data = base64.b64decode(item["image_url"].split(",", 1)[1])
            with Image.open(BytesIO(data)) as image:
                self.assertEqual(image.mode, mode)
        rules = client.responses.create.call_args.kwargs["instructions"]
        self.assertIn("contrastes de color en la variante Color", rules)
        self.assertIn("la forma, la separación tonal", rules)
        self.assertIn("reflejos, brillos o textura", rules)
        for status in auditoria_visual.CONTEXT_STATUSES:
            alternative = {"facts": [{**decision["facts"][0], "status": status}]}
            self.assertEqual(auditoria_visual.context_pixels_pass([self.fact], alternative), status == "correcto")

    def test_legacy_anchor_to_contextual_sample_generation_and_audit(self):
        row = {"id": "P0001", "page": 1, "chapter": "chapter", "source_xhtml": "scene.xhtml",
               "last_xhtml_p": 1, "text": "A brass box."}
        corpus = {"title": "The hidden map", "author": "Example author", "source": str(self.source),
                  "source_sha256": self.source_hash, "paragraphs": [row],
                  "segments": [{"id": "main", "start": row["id"], "end": row["id"]}]}
        atomic_write(self.book / "corpus.json", encode(corpus))
        corpus_hash = sha256((self.book / "corpus.json").read_bytes()).hexdigest()
        ctx = seleccion.work_context(self.book / "corpus.json")
        ctx.update(prospective=True, boundaries=[], slug=self.slug, scene_context_audit="strict")
        card = dict(self.pick, title="Brass box", contribution="Makes the shape clear.", evidence=self.fact["evidence"],
                    page=1, chapter="chapter", segment="main", source_blocks=[], source_proposals=[], value=1,
                    draft_call="mock-draft", origin="discovery", repair=None)
        root = self.book / "contenido"
        (root / "llamadas").mkdir(parents=True)
        with patch.object(seleccion.api, "decisions", side_effect=lambda key, model, inputs, questions, **kwargs: {
                "answers": answers(questions)}) as judge:
            decision, _ = seleccion.audit_card(root, "mock-key", ctx, card, "audit")
        self.assertTrue(decision["eligible"])
        approved_prompt = json.loads(judge.call_args.args[2][-1]["content"][-1]["text"].split("\n")[-1])["prompt"]
        pick = seleccion.describe_pick(card, card, decision, "original")
        selection = dict(book=self.slug, corpus_sha256=corpus_hash, pages=1, reading_scope=seleccion.PROSPECTIVE_VERSION,
                         cards=[{**card, "initial_decision": decision}], scene_context_version=contexto_escena.VERSION,
                         variants=[{"id": "contenido", "picks": [pick]}])
        atomic_write(root / "resultados.json", encode(selection))

        def generate(jobs, folder, *, omit_terminal):
            folder.mkdir()
            [(name, prompt)] = jobs.items()
            self.assertEqual(prompt, approved_prompt)
            path = folder / name
            Image.new("RGB", (1200, 800), "ivory").save(path)
            atomic_write(path.with_suffix(".png.json"), encode({**IMAGE_OPTIONS, "file": name, "request_id": "mock-image",
                         "usage": None, "prompt_sha256": pick["prompt_sha256"], "sha256": png_sha256(path.read_bytes())}))
            return 0

        with patch.object(muestras, "run", side_effect=generate):
            muestras.build([self.slug], collection=self.root, books=[self.slug])
        with patch.object(produccion_imagen, "api_key", side_effect=AssertionError("Unexpected API call")):
            self.assertEqual(produccion_imagen.execute([self.slug], 1, collection=self.root), 0)
        folder = self.book / "imagenes-finales"
        [entry] = json.loads((folder / "escenas.json").read_bytes())["editions"]
        [scene] = entry["scenes"]
        self.assertEqual(scene["scene_context"], pick["scene_context"])
        self.assertEqual(scene["xhtml_path"], [0])
        prior_versions = (auditoria_visual.FIRST_SCENE_VERSION, auditoria_visual.SECOND_SCENE_VERSION)
        versions = (*prior_versions, auditoria_visual.SCENE_VERSION)
        bindings = {auditoria_visual.binding(scene, self.slug, self.source_hash, folder / scene["file"],
                                            scene_version=version) for version in versions}
        self.assertEqual(len(bindings), 3)
        reading = dict.fromkeys(auditoria_visual.BLIND["properties"], "fixture")
        judgment = {**dict.fromkeys(auditoria_visual.FLAGS, True), "source_quote": "A brass box.",
                    "reason": "Caja cerrada.", "uncertain": False}
        facts = {"facts": [{"index": 1, "status": "correcto", "observation": "Caja de latón."}]}
        audited, status = auditoria_visual.review_scene(
            vision_client(reading, judgment, facts), folder, entry, self.source, scene
        )
        self.assertEqual(status, "approved")
        auditoria_visual.require_approved(audited, self.slug, self.source_hash, folder / scene["file"], folder)
        facts_file = (folder / audited["visual_review"]).with_name("context_pixels.json")
        facts_file.write_text("{}")
        with self.assertRaises(ValueError):
            auditoria_visual.require_approved(audited, self.slug, self.source_hash, folder / scene["file"], folder)
