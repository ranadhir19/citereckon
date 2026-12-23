# IP / legal compliance record — CiteReckon

- **Original name**: "CiteReckon" was collision-checked against GitHub on
  2026-12-23: zero existing repositories with that name. The name is
  original to this portfolio.
- **Original code and copy**: all code in this repository was written for
  this repository. BM25 is implemented from the standard published
  formulation of the algorithm (an idea in the public literature for
  decades); no code or text was copied from any existing RAG tool,
  tutorial or paper. From any reference, only the idea was taken.
- **Corpus and gold set**: every document and question in `data/` is
  original and fictional — invented companies (Helios Home, Vertex
  Cloud, Meridian Freight), invented products and invented policies. No
  real company data, no real employer's material, and no third-party
  text is included.
- **License**: MIT, see `LICENSE`.
- **Third-party dependencies**: none. The bench runs on the Python 3
  standard library only, so there are no third-party licenses to comply
  with and nothing to install.
- **Secrets scan**: the repository contains no credentials, tokens or
  personal data. `validate.py` includes a reference scan (employer /
  codename patterns) that must pass before any push, and the published
  tree was additionally scanned with the portfolio reference scanner
  before the first push.
