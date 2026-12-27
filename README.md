![Local Lecture Search](docs/cover.svg)

# Lecture Search — local, citation-aware PDF retrieval

A privacy-first local retrieval prototype for PDF collections. It combines SQLite FTS5 word and character-bigram search, reciprocal-rank fusion and diverse re-ranking, a Windows OCR sidecar, and an optional loopback-only local language-model adapter. The repository contains **only original synthetic fixture generators and aggregate experimental metrics**, not a real lecture collection, private PDFs, extracted text, search indexes, machine names, credentials, or request logs.

## Architecture

1. **Index** text PDFs with relative source paths and 1-based page numbers.
2. **Search** by words, character bigrams, or reciprocal-rank fusion; re-rank for coverage and diverse results.
3. **OCR** image-only pages with Windows built-in OCR. Optionally render each page at 0/90/180/270° and select the most plausible transcription without seeing the evaluation labels.
4. **Sidecar** add OCR text with page provenance to an exclusive new database; the original database and PDFs are not overwritten.
5. **Answer** ask a locally running OpenAI-compatible endpoint on 127.0.0.1 only; no cloud fallback and no proxy/redirect. Require bracketed citation IDs per claim line, preserve source excerpts, and abstain when there is insufficient evidence.

## Quick start (offline test after installing dependencies)

Tested Python 3.13.3, SQLite 3.49.1 with FTS5, PyMuPDF 2.3. OCR uses Windows PowerShell 5.1 and installed Windows OCR language packs (ko, optionally en-US). The core search and synthetic tests do not require a GPU or Windows. Setup may need Internet to install PyMuPDF; runtime does not access the Internet.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
New-Item -ItemType Directory .scratch
.\.venv\Scripts\python.exe make_fixture.py .scratch/corpus .scratch/labels.json
.\.venv\Scripts\python.exe indexer.py .scratch/corpus .scratch/base.db
.\.venv\Scripts\python.exe validate.py .scratch/base.db
.\.venv\Scripts\python.exe search.py .scratch/base.db "Delta calibration" hybrid 5
```

Linux/macOS: use `python3` or your activated environment as the interpreter and `mkdir -p .scratch` (WinRT OCR is Windows-specific). No committed data download. Synthetic generator uses PyMuPDF's CJK font unless `--font` points to an installed Korean-compatible TrueType font. The reported OCR measurements used an installed Windows Korean-compatible font, not a bundled font.

## Reproduce Windows OCR evaluation

Run the existing script as a trusted local script using your usual PowerShell execution policy. It does not change that policy. It renders exclusively into a new output folder. Generate a second test set with `make_fixture.py ... --holdout` (separate destination and label paths).

```powershell
.\run_demo.ps1 -Python ".\.venv\Scripts\python.exe" -RunWinOcr
```

Explicit stages (new output directories only):

```powershell
python ocr_ingest.py prepare <pdf-root> <rotation0-dir> 8 150 0
powershell -NoProfile -File run_winocr.ps1 -Root <rotation0-dir> -Language ko
# Repeat prepare / recognition for 90°, 180°, 270° in separate directories.
python select_ocr.py <rotation0-dir>/selected.json <rotation0-dir>/ocr_results.json <rotation90-dir>/ocr_results.json <rotation180-dir>/ocr_results.json <rotation270-dir>/ocr_results.json
python evaluate_ocr.py <labels.json> <rotation0-dir>/ocr_results.json
python evaluate_ocr.py <labels.json> <rotation0-dir>/selected.json
python ocr_ingest.py ingest <pdf-root> <base.db> <rotation0-dir>/selected.json <with-ocr.db>
```

Angle choice uses a simple transcription plausibility heuristic, not model confidence or ground-truth text. It retains unrotated output unless the best alternative has a clear score margin. CER is character-level Levenshtein distance divided by reference length after NFKC/casefold/whitespace removal; WER uses whitespace-separated words after NFKC/casefold (punctuation retained). These rates may exceed 100% due to insertions.

### Verified synthetic results

| Corpus / method | Pages | CER | WER | Median OCR-only seconds/page |
|---|---:|---:|---:|---:|
| Development, 150 DPI, ko, unrotated | 8 | 23.45% | 27.06% | 0.029 |
| Development, 150 DPI, ko, four-angle selection | 8 | 0.77% | 3.53% | 0.121 |
| Held-out, 150 DPI, ko, unrotated | 8 | 73.76% | 73.33% | 0.028 |
| Held-out, 150 DPI, ko, four-angle selection | 8 | 0.28% | 1.11% | 0.115 |

Development set included six upright and two rotated pages, and held-out set two upright and six rotated pages with different English/Korean text and 90/180/270° source orientations. On the development set, 220 DPI did not improve Korean-engine CER versus 150 DPI. The en-US engine did not reliably recognize Korean. Four-angle method recovered all eight development pages into the separate OCR database (8 new chunks); original fixture DB SHA-256 unchanged. These tests use original generated text, not actual archive-wide ground truth. Rotation-dominant toy fixtures do not establish general OCR accuracy, especially for handwriting, tables, formulas, diagrams or mixed-script text. Rendering time and engine initialization omitted from OCR-only timing. See `results.json` for aggregate results.

## Citation quality

Run `validate.py` on the synthetic base/sidecar. It tests independent ground-truth retrieval paths, safe positive page references, unknown/malformed IDs, uncited lines, abstention, and specifically tests two responses that pass citation format but are factually unsupported or cite the wrong source. The gate checks each claim **line**, not semantic entailment; correctness still requires source-grounded evaluation. The optional labeled seven-question evaluation runs the local model on synthetic data only and measures exact known facts and source-page support, separate from format acceptance.

If a local OpenAI-compatible service is already running:

```powershell
python ask.py .scratch/base.db "What is the Delta calibration interval?" --port 18475 --model local
python validate.py demo-generated/with-ocr.db --model local --port 18475
```

Verified local Gemma12B run on the synthetic OCR-augmented database: 6/6 answerable questions had the known correct fact and exact cited source page (including two claims from the repaired rotated scan), and 1/1 unsupported question correctly abstained. Seven total; one small deterministic fixture, not a general hallucination-rate estimate. Detailed synthetic responses are in synthetic_citation_results.json.

This project does not start/stop a model server, expose a server publicly, or send private data anywhere. Use your own configured model alias/port. Unavailable model responses and insufficient evidence are separate states. A valid citation marker is not proof of truth.

## Limitations and next steps

- Text-only PDF indexing; other formats need separate extractors. Character and word tokenization are heuristic; sample-specific retrieval quality varies.
- OCR candidate scoring can select plausible but incorrect words. More independently labeled real scans and layout-aware OCR are needed before deploying it on a large archive.
- Citation coverage is syntactic, not guaranteed entailment. Use independent factual/source validation and larger blinded evaluations before accepting answers automatically.
- Only the sanitized original code, synthetic fixtures and aggregate results are published. No private lecture corpus or extracted lecture content is distributed. All generated demo artifacts are ignored by Git.


## Publication scope
Personal educational home-lab project, AI-assisted implementation and verification. Results are limited to the stated experiments, not production guarantees. Original implementation and approved synthetic fixtures/aggregate measurements are published; private data and third-party model weights, binaries and media are not. Dependencies and upstream sources retain their own licenses. No open-source license is granted for the original code by this portfolio publication.

CI workflow templates are archived in `docs/`; no GitHub Actions workflow is enabled by this publication. Local verification is documented in VERIFICATION.md.

**Verification:** [local checks and limits](VERIFICATION.md).
