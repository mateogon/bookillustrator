# Illustration costs and density

Budget with two inputs: **narrative words** and **planned illustrations**. Words are stable across fonts and devices. The illustration count drives generation and visual review. Use **virtual pages** to talk about book length and **paragraph IDs** to position an illustration. Dialogue and long descriptive passages can have very different paragraph counts for the same word count.

## What changed since the baseline

The figures below describe the earlier production run. Fresh Spanish selections now use Sol for first drafts. New selections in both languages can request one focused context repair and an additional visual check when scene facts are present. The old per-book estimate excludes these changes. The offline `recall` command costs nothing in API usage.

For a new run, inspect `contenido/resultados.json` for the selected models, recorded rates and text usage by stage. Count `context_pixels.json` alongside the other visual receipts. Separate cached replays from new provider requests. A targeted correction experiment cost an estimated USD 5.44 for 152 successful renders including retries and 52 text requests. This measures a repair batch with editorial intervention. It cannot predict the cost of illustrating a book from scratch.

## Measured production baseline

The November 22, 2026 receipt snapshot covered **16 public-catalog editions**, with **1,395,820 narrative words**, **5,355 virtual pages**, **21,418 paragraphs** and **926 generated illustrations**. The aggregate density was **1 illustration per 1,507 words, 5.8 virtual pages or 23.1 paragraphs**. Each measure divides the full corpus count by the production illustration count. It describes the average density across the collection. The released library retains a subset of the generated images.

The production run cost **USD 36.69**, or **USD 0.69 per 100 corpus pages**. The image model was Image 2.6 Sunburst at 1200 × 800. Costs include measured recovery attempts and cache usage. The separate pilot cost USD 2.34, bringing production plus pilot to **USD 39.03**.

| Pipeline stage | Production USD | USD / 100 corpus pages | Planning rate in USD |
| --- | ---: | ---: | ---: |
| Prepare EPUB and extract prose | 0.00 | 0.000 | 0 in API charges |
| Detect, draft and adapt scenes | 5.85 | 0.109 | 0.0419 per 10,000 words |
| Decisions review and re-review | 1.63 | 0.031 | 0.0117 per 10,000 words |
| Generate images | 27.39 | 0.511 | 0.0296 per illustration |
| Audit the generated images | 1.83 | 0.034 | 0.0020 per illustration |
| Export Color and BOOX EPUBs | 0.00 | 0.000 | 0 in API charges |
| **Total** | **36.69** | **0.685** | |

The reported amounts use historical rates and usage from the run's receipts, before taxes or credits. Two image attempts had uncertain charges and eight were rejected without reported usage. The table excludes attempts without measured usage. Rounded rows can differ from the total. The lab-tested three-pass brief writer ran in Codex. Its paid API cost per book has yet to be measured.

## Estimate a book, chapter or excerpt

Start with this production baseline:

> **Estimated API cost in USD ≈ 0.0536 × (words ÷ 10,000) + 0.03155 × planned illustrations**

For a first estimate, allow about **one illustration per 1,500 words**. If you only know the page count, use **300 words per page** as a planning assumption. A real EPUB repaginates with the screen and font settings. The run's internal page count also includes partially filled segments, which is why its observed 100-page cost differs from the projection for exactly 30,000 words.

| Scope | Narrative words | Planned illustrations | Text and Decisions | Images and visual audit | Estimated total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chapter or excerpt | 7,500 | 5 | USD 0.04 | USD 0.16 | **USD 0.20** |
| 100 planning pages | 30,000 | 20 | USD 0.16 | USD 0.63 | **USD 0.79** |
| 250-page book | 75,000 | 50 | USD 0.40 | USD 1.58 | **USD 1.98** |
| 400-page book | 120,000 | 80 | USD 0.64 | USD 2.52 | **USD 3.17** |

For the 75,000-word book, a setting of one image per **2,000 words** gives about **38 images and USD 1.60**. One per **1,200 words** gives **63 images and USD 2.39**. Use approved images when that count is available. A chapter within a book can reuse earlier text context and cached requests. A chapter run on its own can have different input volume and costs. Image model, quality, retries and audit depth also change the result.

The 16 editions are listed in the [public catalog](../demo-publica/catalogo.json). The aggregates come from the production usage ledger and the matching narrative corpora.
