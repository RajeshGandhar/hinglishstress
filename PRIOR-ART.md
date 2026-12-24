# Prior art

Checked on 2026-12-24 from each project's own page (README, dataset card or arXiv abstract).

## Has someone already done the main idea?

**Partly, yes.** "Do tool-calling bots understand Hinglish, including *kal*, *dedh hazaar* and
*saade 7*?" is already answered by Hinglish ToolBench and Hinglish-FC. This project does not claim that idea.

The nearest open gap, and the one this project takes, is **paired consistency**: hold one request and one
business state fixed, change only the writing with rules that are code, and check whether every version ends in the
same correct state. None of the projects below report that number for Hinglish.

## What exists

| Work | What it is | What it does well | What it leaves open |
| --- | --- | --- | --- |
| [Hinglish ToolBench](https://github.com/Rehan2424/hinglish-toolbench) ([data](https://huggingface.co/datasets/Rehan2424/hinglish-toolbench), CC BY 4.0, code MIT) | 703 test examples, 17 tools, Roman, Devanagari and English | Label-first generation, asking counted as a correct action, confidence intervals, honest notes on verifier bias | One wording per label, written by a model, so writing style and request difficulty are mixed. Scores the call, not a business state |
| [Hinglish-FC test set](https://huggingface.co/datasets/MukulVashistha/hinglish-fc-test) (Apache-2.0 / CC BY 4.0) | 674 Hinglish turns, 300 of them human-written | Human text, an explicit `ask_user` action | No paired versions of a request; only 8 turns in Devanagari |
| [TauIndianBankBench](https://github.com/npci/TauIndianBankBench) ([paper](https://arxiv.org/abs/2610.30161), MIT) | 1,000 retail-banking tasks on the tau2 harness | Scores the final database **and** the required steps, frozen clock, replayable | Measures procedure following, not how the customer writes |
| [Semantic Invariance in Agentic AI](https://arxiv.org/abs/2603.13173) | Eight meaning-preserving English rewrites, seven models, 19 reasoning problems | The same metamorphic idea; found that bigger models were not steadier | English only, reasoning problems, no tools or state |
| [Lost in Execution / MLCL](https://arxiv.org/abs/2601.05366) | Tool calling in Chinese, Hindi and Igbo | Shows failures happen even when intent and tool are right, through argument values in the wrong language | Separate languages, not mixed writing |
| [Code-mixed banking NLU, WNUT 2026](https://aclanthology.org/2026.wnut-1.26/) | Ablation of a 13-layer Hinglish banking pipeline | Finds a normaliser helps a base encoder but is redundant after noisy fine-tuning | Intent labels, not actions. **A warning for this project:** a normaliser may not help a strong model |
| [Code-switching and NLU](https://arxiv.org/abs/2109.14350) | Synthetic code-switched test set for intents and slots | Early evidence that mixing languages hurts task bots | No actions or state |
| [Hinglish-TOP](https://github.com/google-research-datasets/Hinglish-TOP-Dataset) | 10K human-annotated code-switched parses | Large and human-written | Parsing, one version per request |
| [Lost in Simulation](https://arxiv.org/abs/2601.17087) | Human study of simulated users on tau-Bench | Shows model-simulated users misjudge Indian English speakers | A reason to prefer rules and native review over a simulated customer |
| [gpu-sankhya](https://huggingface.co/athrvk/gpu-sankhya) (MIT) | Small model that finds Indian number phrases | Strong coverage of *sava*, *dedh*, *paune* across languages | Amounts only: no dates, no script or spelling repair |
| [dhvani](https://pypi.org/project/dhvani/) (MIT) | Phonetic normaliser for Romanised Hindi | General spelling matching | No dates or amounts |

## What this project adds

1. **Pairs, not samples.** Every base request is written up to 12 ways against the same state, so a difference in
   outcome can only come from the writing.
2. **Rules are code with a stated invariant**, tested on 1,000 generated cases each. No model writes any test text.
3. **Twin cases for *kal* and *parso*.** The same words are used where the state leaves two readings (ask) and where
   state or tense leaves one (act). A bot cannot win by always asking or never asking.
4. **Consistency with clustered intervals**, because versions of one request are not independent samples.
5. **A normaliser measured before and after**, with a held-out set committed before the normaliser was written.
