# FinCouncil

FinCouncil prepares financial review packets for human decision-makers. The default
command uses local calculations and policy records and makes no model or search
requests. Every recommendation requires human review.

## Local setup

Use Python 3.12. In Windows CMD, from the project directory:

~~~cmd
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe main.py --case 0
~~~

The lockfile was generated for Windows AMD64 and Python 3.12. For other platforms,
install from `requirements.txt` and generate a platform-specific lock in a clean
environment using `python scripts/lock_dependencies.py`. This overwrites the
lockfile in that checkout.

## Optional model calls

For a fictional training run without company policies, use

~~~cmd
python main.py --case 0 --demo
~~~

This uses `data/demo_policies.json` and labels the result as a simulation.
It needs no API key or company documents. You can also add `--ai` if you
want optional AI advice and have configured a Groq key.

Copy `.env.example` to `.env` and set `GROQ_API_KEY` locally. Never include the
key in reports. The following commands consume API quota when enabled.

~~~cmd
python main.py --case 0 --ai
python main.py --case 0 --ai --agents
python main.py --case 0 --ai --agents --research
~~~

`--ai` requests one advisory response. `--agents` additionally invokes the three
specialists, which may make multiple model calls. `--research` performs a web search
and supplies unverified snippets. Search results can refer to different companies.
AI notes and specialist traces are advisory and cannot approve a proposal.
The default retry count is zero to avoid repeated requests during quota exhaustion.

## Policy records and review

The supplied policy text is incomplete. Records in `data/policies.json` are marked
`draft` and are excluded from policy lookup. Obtain the actual approved text from
the policy owner. A record must have a unique `id`, `topic`, complete `rule`,
`status` set to `approved`, and a nonempty `source` identifying the approved
document and version. Only a responsible policy owner should change that status.
Optional `keywords` improve lookup.

For the two core policies, also supply reviewed numeric `parameters`. The
`POL-DOA-01` record needs `manager_max` and `cfo_max`. The `POL-ROI-02`
record needs `discount_rate` as a decimal, `min_roi_percent` as a percentage,
and `max_payback_months`. Populate these from the approved documents.
Missing or invalid parameters cause escalation. When both records are approved
and the financial hurdles pass, the program can recommend conditional approval
pending human verification of all other requirements.

The fallback approval thresholds and 10% discount rate in `core/rules.py` are
provisional. Approved parameters take precedence. The displayed risk level is
`UNKNOWN` pending human assessment. The program always returns
`need_human_review=true`. It does not authorize spending.

The financial model assumes an upfront cost, constant annual benefits received
at year-end for NPV, a 10% discount rate, and no residual value. Payback assumes
benefits accrue evenly through the year. IRR is unavailable. Verify these
assumptions for each proposal.

## Container

~~~cmd
docker build -t fincouncil .
docker run --rm fincouncil
~~~

The container defaults to the local review packet. For optional AI calls, supply
environment variables at runtime and pass the same CLI flags. The image uses
the lockfile as constraints alongside the direct requirements. Linux-specific
dependencies may still be resolved by pip. Build and test in the target
environment before rollout.

## Deployment checks

Run the unit tests in the target environment. Have policy owners approve the
policy records and confirm the thresholds. Have reviewers validate sample
outputs against source documents and financial worksheets. Test model and
search availability separately if those optional features will be enabled.
The application is a CLI review aid and has no automatic approval integration.
