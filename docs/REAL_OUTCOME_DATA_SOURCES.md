# Real outcome data sources

The model should be retrained only on outcomes that are tied to the merchant's
own dispute records. Public datasets can help test ingestion, but they should
not be labeled as issuer win/loss truth.

## Recommended sources

1. **Your payment processor export or API**
   Stripe, Adyen, PayPal, Shopify Payments, and similar providers expose
   merchant-scoped dispute records and final outcomes. Export only records the
   merchant is authorized to use, and map final states to `won`, `lost`, or
   `withdrawn`.
2. **GOV.UK Pay disputes API**
   The API documents merchant-scoped disputes and outcomes such as `won` and
   `lost`: https://publicapi.payments.service.gov.uk/v1/disputes
3. **J.P. Morgan Payments dispute API**
   Its documentation describes merchant dispute retrieval and `WON`/`LOST`
   outcomes: https://developer.payments.jpmorgan.com/docs/commerce/dispute-management/how-to/retrieve-disputes
4. **Chargeback management providers**
   Services such as ChargebackHit expose authenticated dispute and
   representment records with outcomes. These require a merchant account and
   license: https://api-docs.chargebackhit.com/

## Useful but not ground truth

The CFPB Consumer Complaint Database and consumer-complaint Kaggle datasets
contain complaints and resolution/dispute fields, but they do not represent
the merchant's card-network representment outcome. Use them for schema tests,
topic analysis, or complaint classification—not for the `outcome_won` target.

## Required training contract

Use `scripts/import_real_outcomes.py` with a CSV containing the 20 model
features from `backend.models.ml_predictor.FEATURE_COLUMNS` and one final
outcome column. The importer writes only the approved feature columns and a
binary `outcome_won` label, discarding unrecognized columns such as names,
emails, addresses, and free-form narratives.

After importing enough records, run:

```powershell
python scripts/retrain_model.py --real-only
```

The training command refuses to retrain below `MIN_REAL_TRAINING_ROWS` (50 by
default). This is a technical minimum, not production validation. No sample
size guarantees accuracy: assess class balance, category coverage, calibration,
learning curves and performance on newer cases.

## Source audit and implemented collection

The eBay research dataset is not publicly released due to privacy (page 10):
https://www.hyadatalab.com/papers/ecommerceCKIM20.pdf
VerdictBench reports 6,000 real-world e-commerce jury cases:
https://arxiv.org/abs/2605.28369
Its dataset metadata declares CC BY-NC 4.0:
https://huggingface.co/datasets/piggi/VerdictBench
It is a different target and does not permit commercial reuse under that license.
It is not used as card-network win/loss training data.

Stripe's merchant-scoped list API exposes live-mode flags, final status and
pagination: https://docs.stripe.com/api/disputes/list
https://docs.stripe.com/api/disputes/object
No payment-processor credential is configured at the time of this audit.
No compatible real final-outcome training records were downloaded.

The collector issues GET requests only, streams all pages, excludes test-mode
and unfinished disputes, deduplicates provider IDs, and omits customer names,
emails, addresses and narratives:

```powershell
# Configure an authorized live read-only STRIPE_SECRET_KEY in local .env.
python scripts/collect_stripe_outcomes.py
# Or process an authorized merchant JSON export:
python scripts/collect_stripe_outcomes.py --input-json <authorized-export.json>
```

Join outcome records to evidence snapshots captured before resolution to obtain
the 20 model features. Do not invent relevance, authentication or risk values
from the label. Normalize currency/amounts consistently with live extraction.
Partial wins, withdrawals and accepted disputes require a different target;
they are excluded from the binary won/lost mapping.

```powershell
python scripts/import_real_outcomes.py <joined-model-features.csv>
python scripts/retrain_model.py backend/data/real/real_outcomes.csv --real-only
```

Tuning uses a separate validation partition, then evaluates on an untouched
test partition. Calibration uses original development folds without pre-fold
SMOTE. Random holdouts are preliminary: temporal or merchant-grouped evaluation,
representative holdouts and an approved release are still required before
claiming production validation. No model is trained or released without data.
