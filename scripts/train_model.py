"""Train the versioned classifier and report its label vocabulary."""

import json
from reference.engine import model, training

if __name__ == "__main__":
    print(
        json.dumps(
            {
                "estimator": type(model.named_steps["svm"]).__name__,
                "training_sentences": len(training),
                "labels": list(model.classes_),
                "seed": model.named_steps["svm"].random_state,
            },
            indent=2,
        )
    )
