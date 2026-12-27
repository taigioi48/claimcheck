# ClaimCheck
A read-only personal agent for open source contributors. It checks whether a bounty has already attracted claims, a competing pull request or a funding cancellation before you volunteer hours of work.

## Demo
Open index.html and choose a status to see the reasoning. Six fictional cases keep personal activity private. Rebuild using Python 3.10+ with python3 scout.py --sample (writes demo.html). Test with python3 -m unittest.

## Live use
On a Fly Sprite 2 with the GitHub connector, allow GET for /search/issues, /repos/{owner}/{repo}, issue details and comments on public repositories only. Run python3 scout.py to generate a private report.html. No token file or third-party Python packages required. Optional GH_HANDLE selects your own comments. To follow specific public issues locally, supply watch.json as a list of objects with url and mine=true. Never publish watch.json or report.html.

The agent looks at 100 recent public issues labeled bounty, ignores common mirrors and inspects up to 12 candidates plus watched items. It highlights dollar amounts in text, not verified payouts. Check eligibility, funding and claims with maintainers. Missing or incomplete data can cause false positives. No automatic public comments, payments or account changes.
