"""Cross-products plus a regularized logistic model for triaging page proofs."""
import hashlib
import json
from collections import Counter

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

from core.errors import DomainError
from domain.signals import extract

MODEL_SPEC = "spill-v1/poly2/scale/logistic-c1/seed241"
ATTENTION_THRESHOLD = 0.55
MIN_SAMPLES_PER_OUTCOME = 5


def fit(samples):
    """Fit one model on the calibration corpus and return its signed pipeline.

    The signature covers the model setting plus every sample's stable code,
    feature vector and label, so the same corpus reproduces the same model.
    """
    labels = [int(sample["observed_spill"]) for sample in samples]
    counts = Counter(labels)
    if min(counts[0], counts[1]) < MIN_SAMPLES_PER_OUTCOME:
        raise DomainError(409, "calibration requires five strips per measured outcome")

    training = [extract(sample) for sample in samples]
    digest_input = [MODEL_SPEC, [
        (sample["code"], features, label)
        for sample, features, label in zip(samples, training, labels, strict=True)
    ]]
    signature = hashlib.sha256(json.dumps(digest_input, separators=(",", ":")).encode()).hexdigest()
    pipeline = make_pipeline(
        PolynomialFeatures(degree=2, include_bias=False),
        StandardScaler(),
        LogisticRegression(C=1, random_state=241, max_iter=500),
    )
    pipeline.fit(training, labels)
    return signature, pipeline


def predict(pipeline, items):
    probabilities = pipeline.predict_proba([extract(item) for item in items])[:, 1]
    return [
        (float(probability), "inspect_first" if probability >= ATTENTION_THRESHOLD else "standard")
        for probability in probabilities
    ]


def score(samples, items):
    signature, pipeline = fit(samples)
    return signature, predict(pipeline, items)
