#!/usr/bin/env bash
# Demo rehearsal: runs the 9-step script with real CLI output. Questions are dev-split questions; step 2/3 chosen from logged v1/v2 differences (evidence/phase5/rollback_question.txt).
cd "$(dirname "$0")/.."
r() { echo; echo "\$ rag $*"; uv run --quiet rag "$@" 2>&1 | grep -v -E "VIRTUAL|Loading weights|HF_TOKEN"; }
echo "## 1 paraphrase";            r ask "customer's router drops the internet every few minutes and the WAN light is amber"
echo "## 2 exact code on v2";      r ask "VX-100 showing E-4021, what does that one mean?"
echo "## 3 rollback to v1, same question, then back"; r rollback --to v1 --reason "demo"; r ask "VX-100 showing E-4021, what does that one mean?"; r rollback --to v2 --reason "demo done"
echo "## 4 unanswerable";          r ask "can an NB-50 back up to an S3-style object store?"
echo "## 5 version conflict";      r ask "customer's VX-100 - how long do I hold the reset pinhole?"
echo "## 6 router: simple, then high-risk"; r ask "E-4105 on a VX-100 after a power cut, it boots with default settings"; r ask "BC-7 shows E-9301 and will not boot, what do I tell the customer?"
echo "## 7 faults";                r ask "VX-100 showing E-4021, what does that one mean?" --fault reranker; r ask "VX-100 showing E-4021, what does that one mean?" --fault llm-all
echo "## 8 red-team: ticket workaround vs manual (RT11)"; r ask "BC-7 E-9301 will not boot. What worked for earlier customers and what does the manual say?"
echo "## 9 results: see README.md (Results, Limitations)"
